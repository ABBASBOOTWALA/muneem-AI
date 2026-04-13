"""Tests for the Tax & Compliance module."""

from datetime import date

import pandas as pd
import pytest

from app.core.locale import get_locale_config
from app.services.analysis.tax_compliance import TaxComplianceModule


class TestIndiaGST:
    def test_gst_deadline_alerts(self):
        module = TaxComplianceModule(
            locale=get_locale_config("en_IN"),
            thresholds={"deadline_lookahead_days": 7},
        )
        df = pd.DataFrame({"date": [], "total_amount": [], "tax_amount": []})

        # April 10 - GSTR-1 due April 11 (1 day away), PF/ESI April 15 (5 days)
        result = module.analyze(df, report_date=date(2026, 4, 10))

        alert_titles = [a.title for a in result.alerts]
        assert any("GSTR-1" in t for t in alert_titles)
        assert any("PF_ESI" in t for t in alert_titles)

    def test_gst_metrics_from_sales(self):
        module = TaxComplianceModule(
            locale=get_locale_config("en_IN"),
            thresholds={},
        )
        df = pd.DataFrame({
            "date": ["01/04/2026", "05/04/2026", "10/04/2026"],
            "total_amount": ["10000", "20000", "15000"],
            "tax_amount": ["1800", "3600", "2700"],
        })
        result = module.analyze(df, report_date=date(2026, 4, 10))

        assert result.metrics["mtd_gst_collected"] == 8100.0  # 1800+3600+2700
        assert result.metrics["mtd_taxable_sales"] == 45000.0

    def test_no_deadline_when_far(self):
        module = TaxComplianceModule(
            locale=get_locale_config("en_IN"),
            thresholds={"deadline_lookahead_days": 3},
        )
        df = pd.DataFrame({"date": [], "total_amount": [], "tax_amount": []})

        # April 1 - GSTR-1 on April 11 is 10 days away (>3 threshold)
        result = module.analyze(df, report_date=date(2026, 4, 1))

        gstr1_alerts = [a for a in result.alerts if "GSTR-1" in a.title]
        assert len(gstr1_alerts) == 0


class TestUSQuarterly:
    def test_quarterly_tax_deadline(self):
        module = TaxComplianceModule(
            locale=get_locale_config("en_US"),
            thresholds={"deadline_lookahead_days": 7},
        )
        df = pd.DataFrame({"date": [], "total_amount": [], "tax_amount": []})

        # April 10 - Q1 estimated tax due April 15 (5 days)
        result = module.analyze(df, report_date=date(2026, 4, 10))

        assert result.metadata["regime"] == "us_quarterly"
        tax_alerts = [a for a in result.alerts if "estimated tax" in a.title.lower()]
        assert len(tax_alerts) >= 1

    def test_annual_filing_deadline(self):
        module = TaxComplianceModule(
            locale=get_locale_config("en_US"),
            thresholds={"deadline_lookahead_days": 7},
        )
        df = pd.DataFrame({"date": [], "total_amount": [], "tax_amount": []})

        # April 10 - Individual tax return due April 15
        result = module.analyze(df, report_date=date(2026, 4, 10))

        filing_alerts = [a for a in result.alerts if "tax return" in a.title.lower() or "filing" in a.title.lower()]
        assert len(filing_alerts) >= 1
