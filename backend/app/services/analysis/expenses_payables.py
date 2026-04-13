"""Expenses & Payables analysis module."""

from datetime import date, timedelta

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    register_module,
)


@register_module("expenses_payables")
class ExpensesPayablesModule(AnalysisModule):
    module_name = "expenses_payables"
    required_fields = ["date", "category", "amount"]
    optional_fields = ["vendor", "description", "payment_method"]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        df = self._parse_dates(df)
        df = self._parse_currency(df, ["amount"])

        today_df = self._filter_by_date(df, report_date)
        metrics = self._compute_metrics(df, today_df, report_date)
        tables = self._build_tables(df, today_df, report_date)
        alerts = self._check_alerts(df, today_df, report_date)

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=[],
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat()},
        )

    def _compute_metrics(self, df: pd.DataFrame, today_df: pd.DataFrame, report_date: date) -> dict:
        today_expenses = today_df["amount"].sum()

        # MTD expenses
        month_start = report_date.replace(day=1)
        all_dates = df[df["date"].notna()].copy()
        all_dates["_date"] = all_dates["date"].apply(
            lambda x: x.date() if hasattr(x, "date") else None
        )
        mtd = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and month_start <= d <= report_date
        )]
        mtd_expenses = mtd["amount"].sum()

        # Monthly average (last 3 months)
        three_months_ago = report_date - timedelta(days=90)
        last_3m = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and three_months_ago <= d <= report_date
        )]
        monthly_avg = last_3m["amount"].sum() / 3 if len(last_3m) > 0 else 0

        return {
            "today_expenses": round(today_expenses, 2),
            "today_transactions": len(today_df),
            "mtd_expenses": round(mtd_expenses, 2),
            "monthly_average": round(monthly_avg, 2),
        }

    def _check_alerts(self, df: pd.DataFrame, today_df: pd.DataFrame, report_date: date) -> list[AlertItem]:
        alerts = []
        spike_pct = self.thresholds.get("expense_spike_pct", 50)

        if len(today_df) == 0:
            return alerts

        # Check for category-level spikes vs monthly average
        all_dates = df[df["date"].notna()].copy()
        all_dates["_date"] = all_dates["date"].apply(
            lambda x: x.date() if hasattr(x, "date") else None
        )
        thirty_days_ago = report_date - timedelta(days=30)
        last_month = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and thirty_days_ago <= d < report_date
        )]

        if len(last_month) == 0:
            return alerts

        # Average daily spend per category over last 30 days
        monthly_by_cat = last_month.groupby("category")["amount"].sum() / 30

        today_by_cat = today_df.groupby("category")["amount"].sum()

        for category, today_amount in today_by_cat.items():
            if category in monthly_by_cat.index:
                daily_avg = monthly_by_cat[category]
                if daily_avg > 0:
                    spike = ((today_amount - daily_avg) / daily_avg) * 100
                    if spike > spike_pct:
                        alerts.append(AlertItem(
                            alert_type="expense_spike",
                            severity="warning",
                            title=f"Expense spike in {category}: {spike:.0f}% above daily average",
                            description=f"Today's spend on {category} ({today_amount:.2f}) is {spike:.0f}% above the 30-day daily average ({daily_avg:.2f}).",
                            data={"category": category, "today": round(today_amount, 2), "avg": round(daily_avg, 2)},
                        ))

        return alerts

    def _build_tables(self, df: pd.DataFrame, today_df: pd.DataFrame, report_date: date) -> list[SummaryTable]:
        tables = []

        # Today's expenses by category
        if len(today_df) > 0:
            by_cat = (
                today_df.groupby("category")
                .agg(total=("amount", "sum"), count=("amount", "count"))
                .sort_values("total", ascending=False)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Expenses by Category (Today)",
                columns=["category", "total", "count"],
                rows=by_cat.to_dict(orient="records"),
            ))

        # Top vendors today
        if "vendor" in today_df.columns and len(today_df) > 0:
            by_vendor = (
                today_df.groupby("vendor")
                .agg(total=("amount", "sum"), count=("amount", "count"))
                .sort_values("total", ascending=False)
                .head(10)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Top Vendors (Today)",
                columns=["vendor", "total", "count"],
                rows=by_vendor.to_dict(orient="records"),
            ))

        # MTD category breakdown
        month_start = report_date.replace(day=1)
        all_dates = df[df["date"].notna()].copy()
        all_dates["_date"] = all_dates["date"].apply(
            lambda x: x.date() if hasattr(x, "date") else None
        )
        mtd = all_dates[all_dates["_date"].apply(
            lambda d: d is not None and month_start <= d <= report_date
        )]
        if len(mtd) > 0:
            mtd_by_cat = (
                mtd.groupby("category")
                .agg(total=("amount", "sum"), count=("amount", "count"))
                .sort_values("total", ascending=False)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="MTD Expenses by Category",
                columns=["category", "total", "count"],
                rows=mtd_by_cat.to_dict(orient="records"),
            ))

        return tables
