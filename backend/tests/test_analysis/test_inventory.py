"""Tests for the Inventory Alerts analysis module."""

from datetime import date

import pandas as pd
import pytest

from app.core.locale import get_locale_config
from app.services.analysis.inventory_alerts import InventoryAlertsModule


@pytest.fixture
def inventory_df():
    return pd.DataFrame({
        "product_name": ["Widget A", "Widget B", "Widget C", "Widget D", "Widget E"],
        "sku_code": ["SKU-A", "SKU-B", "SKU-C", "SKU-D", "SKU-E"],
        "current_stock": ["50", "0", "3", "100", "0"],
        "min_stock_level": ["10", "10", "10", "20", "5"],
        "unit_cost": ["100.00", "200.00", "500.00", "50.00", "300.00"],
        "category": ["Tools", "Gadgets", "Premium", "Basic", "Gadgets"],
    })


@pytest.fixture
def module():
    return InventoryAlertsModule(
        locale=get_locale_config("en_IN"),
        thresholds={"low_stock_threshold": 10},
    )


class TestInventoryAlerts:
    def test_basic_metrics(self, module, inventory_df):
        result = module.analyze(inventory_df, report_date=date(2026, 4, 10))

        assert result.metrics["total_products"] == 5
        assert result.metrics["zero_stock_count"] == 2  # Widget B, Widget E
        assert result.metrics["low_stock_count"] == 1  # Widget C (3 < 10)
        assert result.metrics["healthy_stock_count"] == 2  # Widget A, Widget D

    def test_stock_value(self, module, inventory_df):
        result = module.analyze(inventory_df, report_date=date(2026, 4, 10))

        # 50*100 + 0*200 + 3*500 + 100*50 + 0*300 = 5000 + 0 + 1500 + 5000 + 0 = 11500
        assert result.metrics["total_stock_value"] == 11500.0

    def test_zero_stock_critical_alert(self, module, inventory_df):
        result = module.analyze(inventory_df, report_date=date(2026, 4, 10))

        critical_alerts = [a for a in result.alerts if a.severity == "critical"]
        assert len(critical_alerts) == 1
        assert critical_alerts[0].alert_type == "zero_stock"
        assert "2" in critical_alerts[0].title  # 2 products

    def test_low_stock_warning(self, module, inventory_df):
        result = module.analyze(inventory_df, report_date=date(2026, 4, 10))

        warnings = [a for a in result.alerts if a.severity == "warning"]
        assert any(a.alert_type == "low_stock" for a in warnings)

    def test_out_of_stock_table(self, module, inventory_df):
        result = module.analyze(inventory_df, report_date=date(2026, 4, 10))

        oos_table = next(
            (t for t in result.tables if "Out of Stock" in t.title), None
        )
        assert oos_table is not None
        assert len(oos_table.rows) == 2


class TestInventoryAllInStock:
    def test_no_alerts_when_healthy(self):
        module = InventoryAlertsModule(
            locale=get_locale_config("en_IN"),
            thresholds={"low_stock_threshold": 5},
        )
        df = pd.DataFrame({
            "product_name": ["A", "B"],
            "current_stock": ["50", "100"],
            "min_stock_level": ["10", "20"],
        })
        result = module.analyze(df, report_date=date(2026, 4, 10))

        assert result.metrics["zero_stock_count"] == 0
        assert result.metrics["low_stock_count"] == 0
        assert len(result.alerts) == 0
