"""Custom KPI tracking module - user-defined formulas."""

from datetime import date

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    TrendObservation,
    register_module,
)


@register_module("custom_kpis")
class CustomKPIsModule(AnalysisModule):
    module_name = "custom_kpis"
    required_fields = []
    optional_fields = []

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        """Evaluate user-defined KPIs.

        KPIs are defined in thresholds["custom_kpis"] as a list:
        [
            {
                "name": "Average Revenue Per Customer",
                "formula": "total_revenue / unique_customers",
                "alert_below": 500,
                "alert_above": null,
            },
            ...
        ]

        Available variables for formulas:
        - total_revenue, total_orders, unique_customers, unique_products
        - avg_order_value, total_quantity
        - Any column aggregation: sum_<col>, avg_<col>, count_<col>, min_<col>, max_<col>
        """
        kpi_definitions = self.thresholds.get("custom_kpis", [])

        if not kpi_definitions:
            return AnalysisResult(
                module_name=self.module_name,
                metadata={"note": "No custom KPIs configured"},
            )

        # Build variables from data
        variables = self._build_variables(df)

        results = []
        alerts = []
        trends = []

        for kpi_def in kpi_definitions:
            name = kpi_def.get("name", "Unnamed KPI")
            formula = kpi_def.get("formula", "")
            alert_below = kpi_def.get("alert_below")
            alert_above = kpi_def.get("alert_above")

            try:
                value = self._evaluate_formula(formula, variables)
            except Exception:
                results.append({"name": name, "value": None, "formula": formula, "error": "Formula evaluation failed"})
                continue

            results.append({"name": name, "value": round(value, 2), "formula": formula})

            # Check alert thresholds
            if alert_below is not None and value < alert_below:
                alerts.append(AlertItem(
                    alert_type="custom_kpi_below",
                    severity="warning",
                    title=f"KPI '{name}' below threshold",
                    description=f"Current value: {value:.2f}, threshold: {alert_below}",
                    data={"kpi": name, "value": value, "threshold": alert_below},
                ))
            if alert_above is not None and value > alert_above:
                alerts.append(AlertItem(
                    alert_type="custom_kpi_above",
                    severity="warning",
                    title=f"KPI '{name}' above threshold",
                    description=f"Current value: {value:.2f}, threshold: {alert_above}",
                    data={"kpi": name, "value": value, "threshold": alert_above},
                ))

        # Compute comparison KPIs if comparison data available
        if comparison_data:
            for period_name, comp_df in comparison_data.items():
                if comp_df is None or len(comp_df) == 0:
                    continue
                comp_vars = self._build_variables(comp_df)
                for kpi_def in kpi_definitions:
                    name = kpi_def.get("name", "")
                    formula = kpi_def.get("formula", "")
                    try:
                        current_val = self._evaluate_formula(formula, variables)
                        comp_val = self._evaluate_formula(formula, comp_vars)
                        pct = self._safe_pct_change(current_val, comp_val)
                        trends.append(TrendObservation(
                            metric=name,
                            direction=self._direction(pct),
                            change_percent=pct,
                            period=f"vs {period_name}",
                            description=f"{name}: {current_val:.2f} vs {comp_val:.2f} ({period_name})",
                        ))
                    except Exception:
                        continue

        tables = []
        if results:
            tables.append(SummaryTable(
                title="Custom KPIs",
                columns=["name", "value", "formula"],
                rows=[r for r in results if r.get("value") is not None],
            ))

        return AnalysisResult(
            module_name=self.module_name,
            metrics={"kpis": results},
            trends=trends,
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat()},
        )

    def _build_variables(self, df: pd.DataFrame) -> dict:
        """Build a dict of variables available for formula evaluation."""
        variables = {
            "total_rows": len(df),
        }

        # Common aggregations
        for col in df.columns:
            series = pd.to_numeric(df[col], errors="coerce")
            if series.notna().sum() > 0:
                variables[f"sum_{col}"] = series.sum()
                variables[f"avg_{col}"] = series.mean()
                variables[f"min_{col}"] = series.min()
                variables[f"max_{col}"] = series.max()
                variables[f"count_{col}"] = series.notna().sum()

            variables[f"unique_{col}"] = df[col].nunique()

        # Convenience aliases
        if "total_amount" in df.columns:
            amount = pd.to_numeric(df["total_amount"], errors="coerce").fillna(0)
            variables["total_revenue"] = amount.sum()
            variables["total_orders"] = len(df)
            variables["avg_order_value"] = amount.mean() if len(df) > 0 else 0

        if "customer_name" in df.columns:
            variables["unique_customers"] = df["customer_name"].nunique()

        if "product_name" in df.columns:
            variables["unique_products"] = df["product_name"].nunique()

        if "quantity" in df.columns:
            qty = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)
            variables["total_quantity"] = qty.sum()

        return variables

    def _evaluate_formula(self, formula: str, variables: dict) -> float:
        """Safely evaluate a simple arithmetic formula with variables.

        Only allows: variable names, numbers, +, -, *, /, (, )
        """
        import re

        # Validate formula contains only safe characters
        safe_pattern = r"^[a-zA-Z0-9_\s\+\-\*/\(\)\.]+$"
        if not re.match(safe_pattern, formula):
            raise ValueError(f"Unsafe formula: {formula}")

        # Replace variable names with values
        # Sort by length (longest first) to avoid partial replacements
        sorted_vars = sorted(variables.keys(), key=len, reverse=True)
        expr = formula
        for var_name in sorted_vars:
            expr = expr.replace(var_name, str(float(variables[var_name])))

        # Evaluate - only allow arithmetic
        try:
            result = eval(expr, {"__builtins__": {}}, {})  # noqa: S307
            return float(result)
        except (ZeroDivisionError, TypeError, ValueError) as e:
            raise ValueError(f"Formula evaluation failed: {e}")
