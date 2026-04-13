"""Sales Summary analysis module."""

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


@register_module("sales_summary")
class SalesSummaryModule(AnalysisModule):
    module_name = "sales_summary"
    required_fields = ["date", "total_amount"]
    optional_fields = [
        "product_name", "quantity", "unit_price", "customer_name",
        "category", "channel", "region", "discount", "tax_amount",
    ]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        comparison_data = comparison_data or {}
        df = self._parse_dates(df)
        currency_cols = ["total_amount", "unit_price", "discount", "tax_amount"]
        df = self._parse_currency(df, currency_cols)
        if "quantity" in df.columns:
            df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)

        # Filter to report date
        today_df = self._filter_by_date(df, report_date)

        metrics = self._compute_metrics(df, today_df, report_date)
        trends = self._compute_trends(today_df, comparison_data, report_date)
        alerts = self._check_alerts(metrics, trends)
        tables = self._build_tables(df, today_df)

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=trends,
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat(), "total_rows": len(df)},
        )

    def _compute_metrics(
        self, df: pd.DataFrame, today_df: pd.DataFrame, report_date: date
    ) -> dict:
        today_revenue = today_df["total_amount"].sum()
        today_orders = len(today_df)

        # Period calculations
        from datetime import timedelta
        week_start = report_date - timedelta(days=report_date.weekday())
        month_start = report_date.replace(day=1)
        year_start = date(report_date.year, self.locale.fiscal_year_start_month, 1)
        if report_date < year_start:
            year_start = date(report_date.year - 1, self.locale.fiscal_year_start_month, 1)

        all_dates = df[df["date"].notna()].copy()
        all_dates["_date"] = all_dates["date"].apply(
            lambda x: x.date() if hasattr(x, "date") else None
        )

        wtd = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and week_start <= d <= report_date
        )]
        mtd = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and month_start <= d <= report_date
        )]
        ytd = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and year_start <= d <= report_date
        )]

        aov = today_revenue / today_orders if today_orders > 0 else 0

        metrics = {
            "today_revenue": round(today_revenue, 2),
            "today_orders": today_orders,
            "today_avg_order_value": round(aov, 2),
            "wtd_revenue": round(wtd["total_amount"].sum(), 2),
            "mtd_revenue": round(mtd["total_amount"].sum(), 2),
            "ytd_revenue": round(ytd["total_amount"].sum(), 2),
            "today_quantity_sold": int(today_df["quantity"].sum()) if "quantity" in today_df.columns else 0,
        }

        if "discount" in today_df.columns:
            metrics["today_total_discount"] = round(today_df["discount"].sum(), 2)
        if "tax_amount" in today_df.columns:
            metrics["today_total_tax"] = round(today_df["tax_amount"].sum(), 2)

        # Largest sale today
        if len(today_df) > 0:
            largest = today_df.loc[today_df["total_amount"].idxmax()]
            metrics["largest_sale"] = {
                "amount": round(largest["total_amount"], 2),
                "product": largest.get("product_name", "N/A"),
                "customer": largest.get("customer_name", "N/A"),
            }

        return metrics

    def _compute_trends(
        self,
        today_df: pd.DataFrame,
        comparison_data: dict[str, pd.DataFrame],
        report_date: date,
    ) -> list[TrendObservation]:
        trends = []
        today_revenue = today_df["total_amount"].sum()

        for period_name, comp_df in comparison_data.items():
            if comp_df is None or len(comp_df) == 0:
                continue
            comp_df = self._parse_currency(comp_df, ["total_amount"])
            comp_revenue = comp_df["total_amount"].sum()
            pct = self._safe_pct_change(today_revenue, comp_revenue)
            trends.append(TrendObservation(
                metric="revenue",
                direction=self._direction(pct),
                change_value=round(today_revenue - comp_revenue, 2),
                change_percent=pct,
                period=f"vs {period_name}",
                description=f"Revenue {'up' if (pct or 0) > 0 else 'down'} {abs(pct or 0)}% vs {period_name}",
            ))

        return trends

    def _check_alerts(self, metrics: dict, trends: list) -> list[AlertItem]:
        alerts = []

        # Alert if zero sales
        if metrics["today_revenue"] == 0:
            alerts.append(AlertItem(
                alert_type="zero_sales",
                severity="critical",
                title="No sales recorded today",
                description="There are zero sales transactions for today. Please verify your data source is up to date.",
            ))

        # Alert on significant revenue drop
        drop_threshold = self.thresholds.get("revenue_drop_pct", 30)
        for trend in trends:
            if trend.metric == "revenue" and trend.change_percent is not None:
                if trend.change_percent < -drop_threshold:
                    alerts.append(AlertItem(
                        alert_type="revenue_drop",
                        severity="warning",
                        title=f"Revenue dropped {abs(trend.change_percent)}% {trend.period}",
                        description=f"Today's revenue is significantly lower than {trend.period}.",
                        data={"change_percent": trend.change_percent},
                    ))

        return alerts

    def _build_tables(self, df: pd.DataFrame, today_df: pd.DataFrame) -> list[SummaryTable]:
        tables = []

        # Top 5 products by revenue (today)
        if "product_name" in today_df.columns and len(today_df) > 0:
            top_products = (
                today_df.groupby("product_name")
                .agg(revenue=("total_amount", "sum"), quantity=("quantity", "sum") if "quantity" in today_df.columns else ("total_amount", "count"))
                .sort_values("revenue", ascending=False)
                .head(5)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Top 5 Products by Revenue (Today)",
                columns=["product_name", "revenue", "quantity"],
                rows=top_products.to_dict(orient="records"),
            ))

        # Bottom 5 products
        if "product_name" in today_df.columns and len(today_df) > 0:
            bottom_products = (
                today_df.groupby("product_name")
                .agg(revenue=("total_amount", "sum"))
                .sort_values("revenue", ascending=True)
                .head(5)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Bottom 5 Products by Revenue (Today)",
                columns=["product_name", "revenue"],
                rows=bottom_products.to_dict(orient="records"),
            ))

        # Sales by region
        if "region" in today_df.columns and len(today_df) > 0:
            by_region = (
                today_df.groupby("region")
                .agg(revenue=("total_amount", "sum"), orders=("total_amount", "count"))
                .sort_values("revenue", ascending=False)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Sales by Region (Today)",
                columns=["region", "revenue", "orders"],
                rows=by_region.to_dict(orient="records"),
            ))

        # Sales by category
        if "category" in today_df.columns and len(today_df) > 0:
            by_category = (
                today_df.groupby("category")
                .agg(revenue=("total_amount", "sum"), orders=("total_amount", "count"))
                .sort_values("revenue", ascending=False)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Sales by Category (Today)",
                columns=["category", "revenue", "orders"],
                rows=by_category.to_dict(orient="records"),
            ))

        return tables
