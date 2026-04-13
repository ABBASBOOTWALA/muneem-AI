"""Payments & Receivables analysis module."""

from datetime import date, timedelta

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    register_module,
)


@register_module("payments_receivables")
class PaymentsReceivablesModule(AnalysisModule):
    module_name = "payments_receivables"
    required_fields = ["date", "customer_name", "invoice_amount"]
    optional_fields = ["amount_paid", "balance_due", "due_date", "payment_status"]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        df = self._parse_dates(df)
        if "due_date" in df.columns:
            df = self._parse_dates(df, "due_date")
        df = self._parse_currency(df, ["invoice_amount", "amount_paid", "balance_due"])

        # Compute balance_due if not provided
        if "balance_due" not in df.columns or df["balance_due"].sum() == 0:
            if "amount_paid" in df.columns:
                df["balance_due"] = df["invoice_amount"] - df["amount_paid"]
            else:
                df["balance_due"] = df["invoice_amount"]

        today_df = self._filter_by_date(df, report_date)
        metrics = self._compute_metrics(df, today_df, report_date)
        tables = self._build_tables(df, report_date)
        alerts = self._check_alerts(df, metrics, report_date)

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=[],
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat()},
        )

    def _compute_metrics(self, df: pd.DataFrame, today_df: pd.DataFrame, report_date: date) -> dict:
        # Payments received today
        payments_today = 0.0
        payments_count = 0
        if "amount_paid" in today_df.columns:
            payments_today = today_df["amount_paid"].sum()
            payments_count = (today_df["amount_paid"] > 0).sum()

        # Total outstanding receivables
        outstanding = df[df["balance_due"] > 0].copy()
        total_outstanding = outstanding["balance_due"].sum()

        # Aging buckets
        aging = {"0_30": 0.0, "31_60": 0.0, "61_90": 0.0, "90_plus": 0.0}
        if "due_date" in df.columns:
            for _, row in outstanding.iterrows():
                due = row.get("due_date")
                if due is None or not hasattr(due, "date"):
                    aging["0_30"] += row["balance_due"]
                    continue
                days_overdue = (report_date - due.date()).days
                if days_overdue <= 0:
                    aging["0_30"] += row["balance_due"]
                elif days_overdue <= 30:
                    aging["0_30"] += row["balance_due"]
                elif days_overdue <= 60:
                    aging["31_60"] += row["balance_due"]
                elif days_overdue <= 90:
                    aging["61_90"] += row["balance_due"]
                else:
                    aging["90_plus"] += row["balance_due"]

        # Upcoming payments due in 7 days
        upcoming = 0.0
        upcoming_count = 0
        if "due_date" in df.columns:
            week_ahead = report_date + timedelta(days=7)
            upcoming_mask = outstanding["due_date"].apply(
                lambda x: (report_date <= x.date() <= week_ahead) if hasattr(x, "date") and x is not None else False
            )
            upcoming_df = outstanding[upcoming_mask]
            upcoming = upcoming_df["balance_due"].sum()
            upcoming_count = len(upcoming_df)

        # Collection rate
        total_invoiced = df["invoice_amount"].sum()
        total_collected = df["amount_paid"].sum() if "amount_paid" in df.columns else 0
        collection_rate = (total_collected / total_invoiced * 100) if total_invoiced > 0 else 0

        return {
            "payments_received_today": round(payments_today, 2),
            "payments_count_today": int(payments_count),
            "total_outstanding": round(total_outstanding, 2),
            "aging_0_30": round(aging["0_30"], 2),
            "aging_31_60": round(aging["31_60"], 2),
            "aging_61_90": round(aging["61_90"], 2),
            "aging_90_plus": round(aging["90_plus"], 2),
            "upcoming_due_7days": round(upcoming, 2),
            "upcoming_due_count": upcoming_count,
            "collection_rate_pct": round(collection_rate, 1),
        }

    def _check_alerts(self, df: pd.DataFrame, metrics: dict, report_date: date) -> list[AlertItem]:
        alerts = []
        overdue_threshold = self.thresholds.get("payment_overdue_days", 30)

        # Overdue payments
        if "due_date" in df.columns:
            outstanding = df[df["balance_due"] > 0].copy()
            overdue = outstanding[outstanding["due_date"].apply(
                lambda x: (report_date - x.date()).days > overdue_threshold
                if hasattr(x, "date") and x is not None else False
            )]
            if len(overdue) > 0:
                total_overdue = overdue["balance_due"].sum()
                top_defaulters = (
                    overdue.groupby("customer_name")["balance_due"]
                    .sum()
                    .sort_values(ascending=False)
                    .head(5)
                )
                alerts.append(AlertItem(
                    alert_type="payment_overdue",
                    severity="critical" if total_overdue > metrics.get("total_outstanding", 0) * 0.3 else "warning",
                    title=f"{len(overdue)} payments overdue by more than {overdue_threshold} days",
                    description=f"Total overdue: {total_overdue:.2f}. Top defaulters: {', '.join(top_defaulters.index.tolist())}",
                    data={
                        "total_overdue": round(total_overdue, 2),
                        "count": len(overdue),
                        "top_defaulters": {k: round(v, 2) for k, v in top_defaulters.items()},
                    },
                ))

        # High outstanding aging
        if metrics["aging_90_plus"] > 0:
            alerts.append(AlertItem(
                alert_type="aged_receivables",
                severity="warning",
                title=f"Receivables aged 90+ days: {metrics['aging_90_plus']:.2f}",
                description="There are significant receivables outstanding for more than 90 days. Consider follow-up actions.",
            ))

        return alerts

    def _build_tables(self, df: pd.DataFrame, report_date: date) -> list[SummaryTable]:
        tables = []

        # Aging summary
        tables.append(SummaryTable(
            title="Receivables Aging Summary",
            columns=["period", "amount"],
            rows=[],  # Filled from metrics in report generator
        ))

        # Top outstanding customers
        outstanding = df[df["balance_due"] > 0]
        if len(outstanding) > 0:
            top_customers = (
                outstanding.groupby("customer_name")
                .agg(total_due=("balance_due", "sum"), invoices=("balance_due", "count"))
                .sort_values("total_due", ascending=False)
                .head(10)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Top Outstanding Customers",
                columns=["customer_name", "total_due", "invoices"],
                rows=top_customers.to_dict(orient="records"),
            ))

        return tables
