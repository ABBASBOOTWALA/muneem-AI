"""Tests for CSV/XLSX parsers and locale utilities."""

from pathlib import Path

import pytest

from app.core.locale import (
    format_currency,
    format_currency_short,
    get_locale_config,
    parse_date,
    parse_number,
)
from app.services.data_ingestion.csv_parser import parse_csv
from app.services.data_ingestion.column_mapper import auto_detect_mappings


class TestCSVParser:
    def test_parse_sales_csv(self, sample_sales_csv):
        df, metadata = parse_csv(str(sample_sales_csv))

        assert len(df) == 30
        assert "Date" in df.columns
        assert "Total Amount" in df.columns
        assert metadata["row_count"] == 30
        assert len(metadata["columns"]) == 10

    def test_column_type_detection(self, sample_sales_csv):
        df, metadata = parse_csv(str(sample_sales_csv))

        col_types = {c["name"]: c["detected_type"] for c in metadata["columns"]}
        assert col_types["Date"] == "date"
        assert col_types["Total Amount"] == "currency"
        assert col_types["Product Name"] == "string"

    def test_parse_inventory_csv(self, sample_inventory_csv):
        df, metadata = parse_csv(str(sample_inventory_csv))

        assert len(df) == 15
        assert "Current Stock" in df.columns

    def test_nonexistent_file(self):
        with pytest.raises(Exception):
            parse_csv("/nonexistent/path.csv")


class TestAutoDetectMapping:
    def test_sales_mapping(self, sample_sales_csv):
        _, metadata = parse_csv(str(sample_sales_csv))

        suggestions = auto_detect_mappings(metadata["columns"], "sales")

        mapped_fields = {s["mapped_field"] for s in suggestions}
        assert "date" in mapped_fields
        assert "total_amount" in mapped_fields
        assert "product_name" in mapped_fields

        # Check confidence
        for s in suggestions:
            assert s["confidence"] >= 0.5

    def test_inventory_mapping(self, sample_inventory_csv):
        _, metadata = parse_csv(str(sample_inventory_csv))

        suggestions = auto_detect_mappings(metadata["columns"], "inventory")

        mapped_fields = {s["mapped_field"] for s in suggestions}
        assert "product_name" in mapped_fields
        assert "current_stock" in mapped_fields

    def test_unknown_module(self, sample_sales_csv):
        _, metadata = parse_csv(str(sample_sales_csv))

        suggestions = auto_detect_mappings(metadata["columns"], "nonexistent_module")
        assert suggestions == []


class TestLocale:
    def test_indian_locale(self):
        config = get_locale_config("en_IN")
        assert config.currency_code == "INR"
        assert config.number_format == "indian"
        assert config.fiscal_year_start_month == 4

    def test_us_locale(self):
        config = get_locale_config("en_US")
        assert config.currency_code == "USD"
        assert config.number_format == "western"
        assert config.fiscal_year_start_month == 1

    def test_format_currency_indian(self):
        config = get_locale_config("en_IN")
        assert format_currency(123456.78, config) == "\u20b91,23,456.78"

    def test_format_currency_us(self):
        config = get_locale_config("en_US")
        assert format_currency(123456.78, config) == "$123,456.78"

    def test_format_currency_short_lakhs(self):
        config = get_locale_config("en_IN")
        assert format_currency_short(1250000, config) == "\u20b912.5L"

    def test_format_currency_short_crores(self):
        config = get_locale_config("en_IN")
        assert format_currency_short(15000000, config) == "\u20b91.5Cr"

    def test_format_currency_short_millions(self):
        config = get_locale_config("en_US")
        assert format_currency_short(1500000, config) == "$1.5M"

    def test_parse_date_indian(self):
        dt = parse_date("10/04/2026", "DD/MM/YYYY")
        assert dt is not None
        assert dt.day == 10
        assert dt.month == 4

    def test_parse_date_us(self):
        dt = parse_date("04/10/2026", "MM/DD/YYYY")
        assert dt is not None
        assert dt.month == 4
        assert dt.day == 10

    def test_parse_date_iso(self):
        dt = parse_date("2026-04-10", "YYYY-MM-DD")
        assert dt is not None
        assert dt.year == 2026

    def test_parse_date_invalid(self):
        assert parse_date("not-a-date", "DD/MM/YYYY") is None
        assert parse_date("", "DD/MM/YYYY") is None
        assert parse_date(None, "DD/MM/YYYY") is None

    def test_parse_number_plain(self):
        assert parse_number("12345.67", "western") == 12345.67

    def test_parse_number_with_commas(self):
        assert parse_number("1,23,456.78", "indian") == 123456.78

    def test_parse_number_with_currency(self):
        assert parse_number("\u20b91,000.00", "indian") == 1000.00
        assert parse_number("$1,000.00", "western") == 1000.00

    def test_parse_number_invalid(self):
        assert parse_number("abc", "western") is None
        assert parse_number("", "western") is None
        assert parse_number(None, "western") is None
