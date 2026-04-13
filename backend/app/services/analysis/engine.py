"""Analysis engine orchestrator - runs all enabled modules and merges results."""

import asyncio
import logging
from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.locale import LocaleConfig, get_locale_config
from app.models.column_mapping import ColumnMapping
from app.models.data_source import DataSource
from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    FullAnalysisResult,
    MODULE_REGISTRY,
)

logger = logging.getLogger(__name__)

# Import all modules to trigger registration
import app.services.analysis.sales_summary  # noqa: F401
import app.services.analysis.orders_fulfillment  # noqa: F401
import app.services.analysis.inventory_alerts  # noqa: F401
import app.services.analysis.payments_receivables  # noqa: F401
import app.services.analysis.expenses_payables  # noqa: F401
import app.services.analysis.cash_flow  # noqa: F401
import app.services.analysis.tax_compliance  # noqa: F401
import app.services.analysis.custom_kpis  # noqa: F401


class AnalysisEngine:
    """Orchestrates running analysis modules on data sources."""

    def __init__(self, locale: LocaleConfig | None = None):
        self.locale = locale or get_locale_config()

    async def run(
        self,
        tenant_id: str,
        report_date: date,
        enabled_modules: list[str],
        data_sources: dict[str, pd.DataFrame],
        thresholds: dict | None = None,
        column_mappings: dict[str, list[dict]] | None = None,
    ) -> FullAnalysisResult:
        """Run all enabled analysis modules.

        Args:
            tenant_id: Tenant identifier.
            report_date: Date this report covers.
            enabled_modules: List of module names to run (e.g., ["sales_summary", "inventory_alerts"]).
            data_sources: Dict mapping module names to their DataFrames.
                          A module name maps to its already-loaded DataFrame with canonical column names.
            thresholds: Dict of threshold configs for alert generation.
            column_mappings: Optional dict of module -> list of mapping dicts for renaming columns.

        Returns:
            FullAnalysisResult with all module results and cross-module alerts.
        """
        thresholds = thresholds or {}
        column_mappings = column_mappings or {}

        results = {}
        data_quality = {"modules_run": [], "modules_skipped": [], "errors": []}

        # Run modules in parallel using asyncio.to_thread (pandas is CPU-bound)
        tasks = []
        for module_name in enabled_modules:
            if module_name not in MODULE_REGISTRY:
                data_quality["modules_skipped"].append(
                    {"module": module_name, "reason": "Module not registered"}
                )
                logger.warning("Module '%s' not found in registry", module_name)
                continue

            df = data_sources.get(module_name)
            if df is None or len(df) == 0:
                data_quality["modules_skipped"].append(
                    {"module": module_name, "reason": "No data available"}
                )
                continue

            # Apply column mappings if provided
            mappings = column_mappings.get(module_name, [])
            if mappings:
                df = self._apply_column_mappings(df, mappings)

            tasks.append(self._run_module(module_name, df, report_date, thresholds, data_sources))

        if tasks:
            module_results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in module_results:
                if isinstance(result, Exception):
                    data_quality["errors"].append(str(result))
                    logger.error("Module execution error: %s", str(result))
                elif isinstance(result, AnalysisResult):
                    results[result.module_name] = result
                    data_quality["modules_run"].append(result.module_name)

        # Cross-module alerts
        cross_alerts = self._detect_cross_module_alerts(results)

        return FullAnalysisResult(
            tenant_id=tenant_id,
            report_date=report_date,
            modules=results,
            cross_module_alerts=cross_alerts,
            data_quality=data_quality,
        )

    async def _run_module(
        self,
        module_name: str,
        df: pd.DataFrame,
        report_date: date,
        thresholds: dict,
        all_data: dict[str, pd.DataFrame],
    ) -> AnalysisResult:
        """Run a single analysis module in a thread pool."""
        module_cls = MODULE_REGISTRY[module_name]
        module_thresholds = thresholds.get(module_name, {})
        module_instance: AnalysisModule = module_cls(
            locale=self.locale, thresholds=module_thresholds
        )

        # Build comparison_data for modules that need cross-module data
        comparison_data = {}
        if module_name == "cash_flow":
            comparison_data["sales"] = all_data.get("sales_summary")
            comparison_data["expenses"] = all_data.get("expenses_payables")
            comparison_data["receivables"] = all_data.get("payments_receivables")
        elif module_name == "inventory_alerts":
            comparison_data["sales_30d"] = all_data.get("sales_summary")

        # Run in thread pool since pandas is CPU-bound
        result = await asyncio.to_thread(
            module_instance.analyze, df, report_date, comparison_data
        )
        logger.info(
            "Module '%s' completed: %d metrics, %d alerts, %d tables",
            module_name,
            len(result.metrics),
            len(result.alerts),
            len(result.tables),
        )
        return result

    def _apply_column_mappings(
        self, df: pd.DataFrame, mappings: list[dict]
    ) -> pd.DataFrame:
        """Rename DataFrame columns from source names to canonical field names."""
        rename_map = {}
        for m in mappings:
            source = m.get("source_column", "")
            target = m.get("mapped_field", "")
            if source and target and source in df.columns:
                rename_map[source] = target

        if rename_map:
            df = df.rename(columns=rename_map)
        return df

    def _detect_cross_module_alerts(
        self, results: dict[str, AnalysisResult]
    ) -> list[AlertItem]:
        """Detect alerts that span multiple modules."""
        cross_alerts = []

        sales = results.get("sales_summary")
        expenses = results.get("expenses_payables")
        cash_flow = results.get("cash_flow")

        # Revenue up but cash flow negative
        if sales and cash_flow:
            revenue = sales.metrics.get("today_revenue", 0)
            net_cash = cash_flow.metrics.get("today_net_cash_flow", 0)
            if revenue > 0 and net_cash < 0:
                cross_alerts.append(AlertItem(
                    alert_type="revenue_cash_mismatch",
                    severity="warning",
                    title="Revenue positive but cash flow negative",
                    description=f"Sales show revenue of {revenue:.2f} but net cash flow is {net_cash:.2f}. Check if collections are delayed.",
                    data={"revenue": revenue, "net_cash": net_cash},
                ))

        # Expenses growing faster than revenue
        if sales and expenses:
            mtd_revenue = sales.metrics.get("mtd_revenue", 0)
            mtd_expenses = expenses.metrics.get("mtd_expenses", 0)
            if mtd_revenue > 0 and mtd_expenses > mtd_revenue * 0.9:
                cross_alerts.append(AlertItem(
                    alert_type="expense_revenue_ratio",
                    severity="warning",
                    title="Expenses approaching revenue level",
                    description=f"MTD expenses ({mtd_expenses:.2f}) are at {(mtd_expenses/mtd_revenue*100):.0f}% of MTD revenue ({mtd_revenue:.2f}).",
                    data={"mtd_revenue": mtd_revenue, "mtd_expenses": mtd_expenses},
                ))

        return cross_alerts


async def run_analysis_for_report(
    db: AsyncSession,
    tenant_id: str,
    data_source_ids: list[str],
    enabled_modules: list[str],
    report_date: date,
    locale: LocaleConfig,
    thresholds: dict | None = None,
) -> FullAnalysisResult:
    """High-level function: load data from DB, apply mappings, run engine.

    This is the main entry point called by the report generation pipeline.
    """
    from app.services.data_ingestion.csv_parser import parse_csv
    from app.services.data_ingestion.xlsx_parser import parse_xlsx

    thresholds = thresholds or {}

    # Load data sources and their mappings
    data_frames: dict[str, pd.DataFrame] = {}
    mapping_dicts: dict[str, list[dict]] = {}

    for ds_id in data_source_ids:
        # Load data source
        result = await db.execute(
            select(DataSource).where(DataSource.id == ds_id, DataSource.tenant_id == tenant_id)
        )
        ds = result.scalar_one_or_none()
        if not ds or not ds.file_path:
            continue

        # Parse file
        try:
            if ds.source_type == "csv_upload":
                df, _ = parse_csv(ds.file_path)
            elif ds.source_type == "xlsx_upload":
                df, _ = parse_xlsx(ds.file_path, sheet_name=ds.sheet_name)
            else:
                continue
        except Exception as e:
            logger.error("Failed to load data source %s: %s", ds_id, str(e))
            continue

        # Load column mappings
        mappings_result = await db.execute(
            select(ColumnMapping).where(
                ColumnMapping.data_source_id == ds_id,
                ColumnMapping.tenant_id == tenant_id,
            )
        )
        mappings = mappings_result.scalars().all()

        # Group by module
        for mapping in mappings:
            module = mapping.module
            if module not in mapping_dicts:
                mapping_dicts[module] = []
            mapping_dicts[module].append({
                "source_column": mapping.source_column,
                "mapped_field": mapping.mapped_field,
                "data_type": mapping.data_type,
            })

            # Store the DataFrame for each module that has mappings
            if module not in data_frames:
                data_frames[module] = df.copy()

    # Run engine
    engine = AnalysisEngine(locale=locale)
    return await engine.run(
        tenant_id=tenant_id,
        report_date=report_date,
        enabled_modules=enabled_modules,
        data_sources=data_frames,
        thresholds=thresholds,
        column_mappings=mapping_dicts,
    )
