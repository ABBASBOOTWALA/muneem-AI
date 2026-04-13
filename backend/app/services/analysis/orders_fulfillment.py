"""Orders & Fulfillment analysis module."""

from datetime import date, timedelta

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    TrendObservation,
    register_module,
)


@register_module("orders_fulfillment")
class OrdersFulfillmentModule(AnalysisModule):
    module_name = "orders_fulfillment"
    required_fields = ["order_id", "order_date", "status", "total_amount"]
    optional_fields = ["shipped_date", "delivered_date", "customer_name"]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        df = self._parse_dates(df, "order_date")
        df = self._parse_currency(df, ["total_amount"])
        if "shipped_date" in df.columns:
            df = self._parse_dates(df, "shipped_date")
        if "delivered_date" in df.columns:
            df = self._parse_dates(df, "delivered_date")

        today_df = self._filter_by_date(df, report_date, "order_date")

        metrics = self._compute_metrics(df, today_df, report_date)
        tables = self._build_tables(df, today_df, report_date)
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
        status_col = df["status"].str.lower().str.strip() if "status" in df.columns else pd.Series()
        today_status = today_df["status"].str.lower().str.strip() if "status" in today_df.columns else pd.Series()

        new_orders_today = len(today_df)
        new_orders_value = today_df["total_amount"].sum()

        # Overall pending orders (unfulfilled across all time)
        pending_mask = status_col.isin(["pending", "processing", "confirmed", "unfulfilled"])
        pending_orders = df[pending_mask]

        shipped_today = today_status.isin(["shipped", "dispatched"]).sum()
        delivered_today = today_status.isin(["delivered", "completed"]).sum()
        cancelled_today = today_status.isin(["cancelled", "canceled", "returned"]).sum()

        total_today = len(today_df)
        fulfilled_today = shipped_today + delivered_today
        fulfillment_rate = (fulfilled_today / total_today * 100) if total_today > 0 else 0

        cancellation_value = 0
        if len(today_df) > 0:
            cancelled_mask = today_status.isin(["cancelled", "canceled", "returned"])
            cancellation_value = today_df[cancelled_mask]["total_amount"].sum()

        return {
            "new_orders_today": new_orders_today,
            "new_orders_value": round(new_orders_value, 2),
            "pending_orders_total": len(pending_orders),
            "pending_orders_value": round(pending_orders["total_amount"].sum(), 2),
            "shipped_today": int(shipped_today),
            "delivered_today": int(delivered_today),
            "cancelled_today": int(cancelled_today),
            "cancellation_value": round(cancellation_value, 2),
            "fulfillment_rate_pct": round(fulfillment_rate, 1),
        }

    def _check_alerts(self, df: pd.DataFrame, metrics: dict, report_date: date) -> list[AlertItem]:
        alerts = []
        overdue_days = self.thresholds.get("pending_order_overdue_days", 7)

        # Check for old pending orders
        if "status" in df.columns and "order_date" in df.columns:
            status_lower = df["status"].str.lower().str.strip()
            pending = df[status_lower.isin(["pending", "processing", "confirmed", "unfulfilled"])].copy()
            if len(pending) > 0:
                cutoff = report_date - timedelta(days=overdue_days)
                overdue = pending[pending["order_date"].apply(
                    lambda x: x.date() < cutoff if hasattr(x, "date") and x is not None else False
                )]
                if len(overdue) > 0:
                    alerts.append(AlertItem(
                        alert_type="overdue_orders",
                        severity="warning",
                        title=f"{len(overdue)} orders pending for more than {overdue_days} days",
                        description=f"There are {len(overdue)} orders that have been pending for over {overdue_days} days.",
                        data={"count": len(overdue), "value": round(overdue["total_amount"].sum(), 2)},
                    ))

        # High cancellation rate
        if metrics["new_orders_today"] > 0:
            cancel_rate = metrics["cancelled_today"] / metrics["new_orders_today"] * 100
            cancel_threshold = self.thresholds.get("cancellation_rate_pct", 20)
            if cancel_rate > cancel_threshold:
                alerts.append(AlertItem(
                    alert_type="high_cancellation",
                    severity="warning",
                    title=f"High cancellation rate: {cancel_rate:.0f}%",
                    description=f"{metrics['cancelled_today']} orders cancelled today out of {metrics['new_orders_today']}.",
                ))

        return alerts

    def _build_tables(self, df: pd.DataFrame, today_df: pd.DataFrame, report_date: date) -> list[SummaryTable]:
        tables = []

        # Order status breakdown today
        if "status" in today_df.columns and len(today_df) > 0:
            status_summary = (
                today_df.groupby(today_df["status"].str.strip())
                .agg(count=("total_amount", "count"), value=("total_amount", "sum"))
                .sort_values("count", ascending=False)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Order Status Breakdown (Today)",
                columns=["status", "count", "value"],
                rows=status_summary.to_dict(orient="records"),
            ))

        return tables
