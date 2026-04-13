"""Tests for the Sales Summary analysis module."""

from datetime import date

import pandas as pd
import pytest

from app.core.locale import get_locale_config
from app.services.analysis.sales_summary import SalesSummaryModule


@pytest.fixture
def sales_df():
    """Sample sales DataFrame with canonical column names."""
    return pd.DataFrame({
        "date": ["01/04/2026", "01/04/2026", "02/04/2026", "02/04/2026", "03/04/2026"],
        "product_name": ["Widget A", "Widget B", "Widget A", "Widget C", "Widget B"],
        "quantity": ["10", "5", "8", "3", "12"],
        "unit_price": ["100.00", "200.00", "100.00", "500.00", "200.00"],
        "total_amount": ["1000.00", "1000.00", "800.00", "1500.00", "2400.00"],
        "customer_name": ["Alice", "Bob", "Alice", "Charlie", "Bob"],
        "category": ["Tools", "Gadgets", "Tools", "Premium", "Gadgets"],
        "region": ["North", "South", "North", "East", "South"],
        "discount": ["0", "50.00", "0", "100.00", "0"],
        "tax_amount": ["180.00", "171.00", "144.00", "252.00", "432.00"],
    })


@pytest.fixture
def module():
    locale = get_locale_config("en_IN")
    return SalesSummaryModule(locale=locale, thresholds={})


class TestSalesSummary:
    def test_basic_metrics(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 1))

        assert result.module_name == "sales_summary"
        assert result.metrics["today_revenue"] == 2000.0  # 1000 + 1000
        assert result.metrics["today_orders"] == 2
        assert result.metrics["today_avg_order_value"] == 1000.0

    def test_mtd_revenue(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 3))

        # All 5 rows are in April
        assert result.metrics["mtd_revenue"] == 6700.0  # 1000+1000+800+1500+2400

    def test_top_products_table(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 2))

        # On April 2: Widget A (800) and Widget C (1500)
        top_table = next(
            (t for t in result.tables if "Top 5" in t.title), None
        )
        assert top_table is not None
        assert len(top_table.rows) == 2
        assert top_table.rows[0]["product_name"] == "Widget C"  # 1500 > 800

    def test_zero_sales_alert(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 15))

        # No data for April 15
        assert result.metrics["today_revenue"] == 0
        assert any(a.alert_type == "zero_sales" for a in result.alerts)

    def test_largest_sale(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 2))

        assert result.metrics["largest_sale"]["amount"] == 1500.0
        assert result.metrics["largest_sale"]["product"] == "Widget C"

    def test_sales_by_region(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 2))

        region_table = next(
            (t for t in result.tables if "Region" in t.title), None
        )
        assert region_table is not None
        assert len(region_table.rows) == 2  # North + East on April 2

    def test_discount_and_tax(self, module, sales_df):
        result = module.analyze(sales_df, report_date=date(2026, 4, 1))

        assert result.metrics["today_total_discount"] == 50.0
        assert result.metrics["today_total_tax"] == 351.0  # 180 + 171
