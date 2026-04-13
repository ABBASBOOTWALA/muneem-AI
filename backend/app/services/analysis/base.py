"""Base class for analysis modules and shared data structures."""

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any

import pandas as pd
from pydantic import BaseModel, Field

from app.core.locale import LocaleConfig


class TrendObservation(BaseModel):
    """A single trend observation (e.g., 'Sales up 15% vs yesterday')."""
    metric: str
    direction: str  # "up", "down", "flat"
    change_value: float | None = None
    change_percent: float | None = None
    period: str = ""  # "vs yesterday", "vs last week", etc.
    description: str = ""


class AlertItem(BaseModel):
    """A single alert triggered by threshold violation."""
    alert_type: str
    severity: str  # "info", "warning", "critical"
    title: str
    description: str
    data: dict = Field(default_factory=dict)


class SummaryTable(BaseModel):
    """A tabular summary (e.g., top 5 products)."""
    title: str
    columns: list[str]
    rows: list[dict[str, Any]]


class AnalysisResult(BaseModel):
    """Output from a single analysis module."""
    module_name: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    trends: list[TrendObservation] = Field(default_factory=list)
    alerts: list[AlertItem] = Field(default_factory=list)
    tables: list[SummaryTable] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class FullAnalysisResult(BaseModel):
    """Combined output from all analysis modules."""
    tenant_id: str
    report_date: date
    modules: dict[str, AnalysisResult] = Field(default_factory=dict)
    cross_module_alerts: list[AlertItem] = Field(default_factory=list)
    data_quality: dict[str, Any] = Field(default_factory=dict)


# Module registry
MODULE_REGISTRY: dict[str, type["AnalysisModule"]] = {}


def register_module(name: str):
    """Decorator to register an analysis module."""
    def decorator(cls):
        MODULE_REGISTRY[name] = cls
        return cls
    return decorator


class AnalysisModule(ABC):
    """Abstract base class for all analysis modules."""

    module_name: str = ""
    required_fields: list[str] = []
    optional_fields: list[str] = []

    def __init__(self, locale: LocaleConfig, thresholds: dict | None = None):
        self.locale = locale
        self.thresholds = thresholds or {}

    @abstractmethod
    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        """Run analysis on the provided DataFrame.

        Args:
            df: DataFrame with columns already mapped to canonical field names.
            report_date: The date this report covers.
            comparison_data: Optional dict of DataFrames for comparison periods
                            (keys: "yesterday", "last_week", "last_month", "last_year").

        Returns:
            AnalysisResult with metrics, trends, alerts, and tables.
        """
        ...

    def _safe_pct_change(self, current: float, previous: float) -> float | None:
        """Calculate percentage change safely."""
        if previous == 0:
            return None
        return round(((current - previous) / abs(previous)) * 100, 1)

    def _direction(self, change_pct: float | None) -> str:
        if change_pct is None:
            return "flat"
        if change_pct > 1:
            return "up"
        if change_pct < -1:
            return "down"
        return "flat"

    def _parse_dates(self, df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
        """Parse date column using locale-aware parsing."""
        if date_col not in df.columns:
            return df
        df = df.copy()
        from app.core.locale import parse_date
        df[date_col] = df[date_col].apply(
            lambda x: parse_date(str(x), self.locale.date_format) if pd.notna(x) else None
        )
        return df

    def _parse_currency(self, df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
        """Parse currency columns to float."""
        df = df.copy()
        from app.core.locale import parse_number
        for col in columns:
            if col in df.columns:
                df[col] = df[col].apply(
                    lambda x: parse_number(str(x), self.locale.number_format) if pd.notna(x) else 0.0
                )
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        return df

    def _filter_by_date(
        self, df: pd.DataFrame, target_date: date, date_col: str = "date"
    ) -> pd.DataFrame:
        """Filter DataFrame to rows matching the target date."""
        if date_col not in df.columns:
            return df
        mask = df[date_col].apply(
            lambda x: x.date() == target_date if isinstance(x, datetime) else False
        )
        return df[mask]
