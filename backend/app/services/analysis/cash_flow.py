"""Cash Flow Snapshot analysis module."""

from datetime import date, timedelta

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    register_module,
)


@register_module("cash_flow")
class CashFlowModule(AnalysisModule):
    module_name = "cash_flow"
    required_fields = ["date", "amount"]
    optional_fields = ["category", "description", "payment_status"]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        """Analyze cash flow using combined inflow/outflow data.

        Expects data from comparison_data with keys:
        - "sales": sales/collections data (inflows)
        - "expenses": expense/payment data (outflows)
        - "receivables": outstanding receivables for projection
        - "payables": outstanding payables for projection

        If comparison_data is empty, attempts to use the main df
        with positive amounts = inflows, negative = outflows.
        """
        comparison_data = comparison_data or {}

        sales_df = comparison_data.get("sales")
        expenses_df = comparison_data.get("expenses")
        receivables_df = comparison_data.get("receivables")

        metrics = {}
        tables = []
        alerts = []

        # Today's cash in/out
        today_inflow = 0.0
        today_outflow = 0.0
        week_inflow = 0.0
        week_outflow = 0.0
        week_start = report_date - timedelta(days=report_date.weekday())

        if sales_df is not None and len(sales_df) > 0:
            sales_df = self._parse_dates(sales_df)
            sales_df = self._parse_currency(sales_df, ["total_amount", "amount_paid"])
            amount_col = "amount_paid" if "amount_paid" in sales_df.columns else "total_amount"

            today_sales = self._filter_by_date(sales_df, report_date)
            today_inflow = today_sales[amount_col].sum()

            # Week inflow
            all_dates = sales_df[sales_df["date"].notna()].copy()
            all_dates["_date"] = all_dates["date"].apply(
                lambda x: x.date() if hasattr(x, "date") else None
            )
            week_sales = all_dates[all_dates["_date"].apply(
                lambda d: d is not None and week_start <= d <= report_date
            )]
            week_inflow = week_sales[amount_col].sum()

        if expenses_df is not None and len(expenses_df) > 0:
            expenses_df = self._parse_dates(expenses_df)
            expenses_df = self._parse_currency(expenses_df, ["amount"])

            today_exp = self._filter_by_date(expenses_df, report_date)
            today_outflow = today_exp["amount"].sum()

            all_dates = expenses_df[expenses_df["date"].notna()].copy()
            all_dates["_date"] = all_dates["date"].apply(
                lambda x: x.date() if hasattr(x, "date") else None
            )
            week_exp = all_dates[all_dates["_date"].apply(
                lambda d: d is not None and week_start <= d <= report_date
            )]
            week_outflow = week_exp["amount"].sum()

        # If no separate data, use main df
        if sales_df is None and expenses_df is None and len(df) > 0:
            df = self._parse_dates(df)
            df = self._parse_currency(df, ["amount"])
            today_main = self._filter_by_date(df, report_date)
            today_inflow = today_main[today_main["amount"] > 0]["amount"].sum()
            today_outflow = abs(today_main[today_main["amount"] < 0]["amount"].sum())

        today_net = today_inflow - today_outflow
        week_net = week_inflow - week_outflow

        metrics = {
            "today_inflow": round(today_inflow, 2),
            "today_outflow": round(today_outflow, 2),
            "today_net_cash_flow": round(today_net, 2),
            "week_inflow": round(week_inflow, 2),
            "week_outflow": round(week_outflow, 2),
            "week_net_cash_flow": round(week_net, 2),
        }

        # Cash flow projection
        projections = self._project_cash_flow(
            today_net, receivables_df, expenses_df, report_date
        )
        metrics.update(projections)

        # Cash crunch alert
        cash_threshold = self.thresholds.get("cash_crunch_threshold", 0)
        for period, key in [("7 days", "projected_7d"), ("14 days", "projected_14d"), ("30 days", "projected_30d")]:
            if key in metrics and metrics[key] < cash_threshold:
                alerts.append(AlertItem(
                    alert_type="cash_crunch",
                    severity="critical",
                    title=f"Projected cash crunch in {period}",
                    description=f"Projected cash position in {period}: {metrics[key]:.2f}. Below threshold of {cash_threshold:.2f}.",
                    data={"projected": metrics[key], "threshold": cash_threshold, "period": period},
                ))
                break  # Only alert for the nearest crunch

        # Negative daily cash flow alert
        if today_net < 0 and abs(today_net) > today_inflow * 0.5:
            alerts.append(AlertItem(
                alert_type="negative_cash_flow",
                severity="warning",
                title=f"Negative cash flow today: {today_net:.2f}",
                description=f"Outflows ({today_outflow:.2f}) significantly exceeded inflows ({today_inflow:.2f}).",
            ))

        # Daily cash flow table
        tables.append(SummaryTable(
            title="Cash Flow Summary",
            columns=["period", "inflow", "outflow", "net"],
            rows=[
                {"period": "Today", "inflow": round(today_inflow, 2), "outflow": round(today_outflow, 2), "net": round(today_net, 2)},
                {"period": "This Week", "inflow": round(week_inflow, 2), "outflow": round(week_outflow, 2), "net": round(week_net, 2)},
            ],
        ))

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=[],
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat()},
        )

    def _project_cash_flow(
        self,
        current_net: float,
        receivables_df: pd.DataFrame | None,
        expenses_df: pd.DataFrame | None,
        report_date: date,
    ) -> dict:
        """Simple projection based on pending receivables and average daily outflow."""
        projections = {}

        # Estimate daily outflow from recent expenses
        daily_outflow = 0.0
        if expenses_df is not None and len(expenses_df) > 0:
            expenses_df = self._parse_dates(expenses_df)
            expenses_df = self._parse_currency(expenses_df, ["amount"])
            thirty_days_ago = report_date - timedelta(days=30)
            all_dates = expenses_df[expenses_df["date"].notna()].copy()
            all_dates["_date"] = all_dates["date"].apply(
                lambda x: x.date() if hasattr(x, "date") else None
            )
            recent = all_dates[all_dates["_date"].apply(
                lambda d: d is not None and thirty_days_ago <= d <= report_date
            )]
            if len(recent) > 0:
                daily_outflow = recent["amount"].sum() / 30

        # Estimate inflow from pending receivables
        expected_inflow_7d = 0.0
        expected_inflow_14d = 0.0
        expected_inflow_30d = 0.0
        if receivables_df is not None and "due_date" in receivables_df.columns:
            receivables_df = self._parse_dates(receivables_df, "due_date")
            receivables_df = self._parse_currency(receivables_df, ["balance_due"])
            outstanding = receivables_df[receivables_df["balance_due"] > 0]
            for days, key in [(7, "7d"), (14, "14d"), (30, "30d")]:
                cutoff = report_date + timedelta(days=days)
                due_in_period = outstanding[outstanding["due_date"].apply(
                    lambda x: x is not None and hasattr(x, "date") and x.date() <= cutoff
                )]
                if key == "7d":
                    expected_inflow_7d = due_in_period["balance_due"].sum()
                elif key == "14d":
                    expected_inflow_14d = due_in_period["balance_due"].sum()
                else:
                    expected_inflow_30d = due_in_period["balance_due"].sum()

        for days, inflow, key in [
            (7, expected_inflow_7d, "projected_7d"),
            (14, expected_inflow_14d, "projected_14d"),
            (30, expected_inflow_30d, "projected_30d"),
        ]:
            projected = current_net + inflow - (daily_outflow * days)
            projections[key] = round(projected, 2)

        projections["avg_daily_outflow"] = round(daily_outflow, 2)

        return projections
