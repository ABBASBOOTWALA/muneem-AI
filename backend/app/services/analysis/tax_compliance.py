"""Tax & Compliance Alerts module - supports India (GST) and US (quarterly tax)."""

from datetime import date, timedelta

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    register_module,
)

# India GST filing deadlines (day of month)
INDIA_DEADLINES = {
    "GSTR-1": {"day": 11, "description": "GSTR-1 filing (outward supplies)"},
    "GSTR-3B": {"day": 20, "description": "GSTR-3B filing (summary return)"},
    "TDS_Payment": {"day": 7, "description": "TDS payment to government"},
    "PF_ESI": {"day": 15, "description": "PF/ESI contribution deposit"},
}

# India advance tax installment dates
INDIA_ADVANCE_TAX = [
    (6, 15, "Advance Tax - 1st installment (15% of estimated tax)"),
    (9, 15, "Advance Tax - 2nd installment (45% cumulative)"),
    (12, 15, "Advance Tax - 3rd installment (75% cumulative)"),
    (3, 15, "Advance Tax - 4th installment (100% cumulative)"),
]

# US quarterly estimated tax dates
US_QUARTERLY_TAX = [
    (4, 15, "Q1 estimated tax payment (1040-ES)"),
    (6, 15, "Q2 estimated tax payment (1040-ES)"),
    (9, 15, "Q3 estimated tax payment (1040-ES)"),
    (1, 15, "Q4 estimated tax payment (1040-ES)"),
]

US_ANNUAL_DEADLINES = [
    (1, 31, "W-2/1099 distribution deadline"),
    (3, 15, "S-Corp / Partnership tax return (Form 1065/1120-S)"),
    (4, 15, "Individual / C-Corp tax return"),
]


@register_module("tax_compliance")
class TaxComplianceModule(AnalysisModule):
    module_name = "tax_compliance"
    required_fields = []
    optional_fields = ["date", "total_amount", "tax_amount"]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        if self.locale.tax_regime == "india_gst":
            return self._analyze_india_gst(df, report_date)
        elif self.locale.tax_regime == "us_quarterly":
            return self._analyze_us_tax(df, report_date)
        else:
            return AnalysisResult(
                module_name=self.module_name,
                metadata={"note": f"No tax analysis for regime: {self.locale.tax_regime}"},
            )

    def _analyze_india_gst(self, df: pd.DataFrame, report_date: date) -> AnalysisResult:
        alerts = []
        metrics = {}
        tables = []

        # GST summary from sales data
        if "tax_amount" in df.columns and len(df) > 0:
            df = self._parse_currency(df, ["tax_amount", "total_amount"])
            df = self._parse_dates(df)

            month_start = report_date.replace(day=1)
            all_dates = df[df["date"].notna()].copy()
            all_dates["_date"] = all_dates["date"].apply(
                lambda x: x.date() if hasattr(x, "date") else None
            )
            mtd = all_dates[all_dates["_date"].apply(
                lambda d: d is not None and month_start <= d <= report_date
            )]

            metrics["mtd_gst_collected"] = round(mtd["tax_amount"].sum(), 2) if "tax_amount" in mtd.columns else 0.0
            metrics["mtd_taxable_sales"] = round(mtd["total_amount"].sum(), 2) if "total_amount" in mtd.columns else 0.0

        # Upcoming deadline alerts
        lookahead_days = self.thresholds.get("deadline_lookahead_days", 7)
        for name, info in INDIA_DEADLINES.items():
            deadline = self._next_deadline(report_date, info["day"])
            days_until = (deadline - report_date).days
            if 0 <= days_until <= lookahead_days:
                severity = "critical" if days_until <= 2 else "warning"
                alerts.append(AlertItem(
                    alert_type="tax_deadline",
                    severity=severity,
                    title=f"{name} due in {days_until} days ({deadline.isoformat()})",
                    description=info["description"],
                    data={"deadline": deadline.isoformat(), "days_until": days_until},
                ))

        # Advance tax installments
        for month, day, desc in INDIA_ADVANCE_TAX:
            try:
                year = report_date.year if month >= report_date.month else report_date.year + 1
                deadline = date(year, month, day)
            except ValueError:
                continue
            days_until = (deadline - report_date).days
            if 0 <= days_until <= lookahead_days:
                alerts.append(AlertItem(
                    alert_type="advance_tax",
                    severity="warning",
                    title=f"Advance tax due in {days_until} days ({deadline.isoformat()})",
                    description=desc,
                    data={"deadline": deadline.isoformat()},
                ))

        # MSME payment compliance (45-day rule)
        msme_days = self.thresholds.get("msme_payment_days", 45)
        # This would check vendor payments if payables data available

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=[],
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat(), "regime": "india_gst"},
        )

    def _analyze_us_tax(self, df: pd.DataFrame, report_date: date) -> AnalysisResult:
        alerts = []
        metrics = {}

        # Tax summary
        if "tax_amount" in df.columns and len(df) > 0:
            df = self._parse_currency(df, ["tax_amount", "total_amount"])
            df = self._parse_dates(df)

            month_start = report_date.replace(day=1)
            all_dates = df[df["date"].notna()].copy()
            all_dates["_date"] = all_dates["date"].apply(
                lambda x: x.date() if hasattr(x, "date") else None
            )
            mtd = all_dates[all_dates["_date"].apply(
                lambda d: d is not None and month_start <= d <= report_date
            )]

            metrics["mtd_sales_tax_collected"] = round(mtd["tax_amount"].sum(), 2) if "tax_amount" in mtd.columns else 0.0
            metrics["mtd_taxable_sales"] = round(mtd["total_amount"].sum(), 2) if "total_amount" in mtd.columns else 0.0

        # Quarterly estimated tax deadlines
        lookahead_days = self.thresholds.get("deadline_lookahead_days", 7)
        for month, day, desc in US_QUARTERLY_TAX:
            try:
                year = report_date.year
                deadline = date(year, month, day)
                if deadline < report_date:
                    deadline = date(year + 1, month, day)
            except ValueError:
                continue
            days_until = (deadline - report_date).days
            if 0 <= days_until <= lookahead_days:
                alerts.append(AlertItem(
                    alert_type="tax_deadline",
                    severity="critical" if days_until <= 2 else "warning",
                    title=f"Estimated tax payment due in {days_until} days ({deadline.isoformat()})",
                    description=desc,
                    data={"deadline": deadline.isoformat(), "days_until": days_until},
                ))

        # Annual deadlines
        for month, day, desc in US_ANNUAL_DEADLINES:
            try:
                year = report_date.year
                deadline = date(year, month, day)
                if deadline < report_date:
                    deadline = date(year + 1, month, day)
            except ValueError:
                continue
            days_until = (deadline - report_date).days
            if 0 <= days_until <= lookahead_days:
                alerts.append(AlertItem(
                    alert_type="annual_filing",
                    severity="warning",
                    title=f"Filing deadline in {days_until} days ({deadline.isoformat()})",
                    description=desc,
                    data={"deadline": deadline.isoformat()},
                ))

        # 1099 threshold tracking ($600)
        threshold_1099 = self.thresholds.get("threshold_1099", 600)
        metrics["threshold_1099"] = threshold_1099

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=[],
            alerts=alerts,
            tables=[],
            metadata={"report_date": report_date.isoformat(), "regime": "us_quarterly"},
        )

    def _next_deadline(self, report_date: date, day_of_month: int) -> date:
        """Get the next occurrence of a monthly deadline."""
        try:
            this_month = report_date.replace(day=day_of_month)
        except ValueError:
            # Handle months with fewer days
            import calendar
            last_day = calendar.monthrange(report_date.year, report_date.month)[1]
            this_month = report_date.replace(day=min(day_of_month, last_day))

        if this_month >= report_date:
            return this_month
        # Next month
        if report_date.month == 12:
            next_month = date(report_date.year + 1, 1, day_of_month)
        else:
            try:
                next_month = date(report_date.year, report_date.month + 1, day_of_month)
            except ValueError:
                import calendar
                last_day = calendar.monthrange(report_date.year, report_date.month + 1)[1]
                next_month = date(report_date.year, report_date.month + 1, min(day_of_month, last_day))
        return next_month
