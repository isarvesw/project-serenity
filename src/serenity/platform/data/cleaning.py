"""Data validation and cleaning with 6 quality checks."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class QualityReport:
    """Result of data quality validation."""

    symbol: str
    passed: bool = False
    issues: list[str] = field(default_factory=list)
    rows_before: int = 0
    rows_after: int = 0


class DataCleaner:
    """Validates and cleans OHLCV data with 6 quality checks."""

    def __init__(self, max_gap_days: int = 5, staleness_days: int = 1):
        self._max_gap_days = max_gap_days
        self._staleness_days = staleness_days

    def validate_and_clean(self, df: pd.DataFrame, symbol: str) -> tuple[pd.DataFrame, QualityReport]:
        """Run all quality checks and return cleaned data + report."""
        report = QualityReport(symbol=symbol, rows_before=len(df))

        if df.empty:
            report.passed = False
            report.issues.append("Empty DataFrame")
            return df, report

        df = df.copy()
        issues: list[str] = []

        # 1. No gaps (missing trading days beyond threshold)
        df = self._check_gaps(df, issues)

        # 2. No negative prices
        df = self._check_negative_prices(df, issues)

        # 3. Volume > 0
        df = self._check_volume(df, issues)

        # 4. OHLC consistency (high >= low, high >= open/close, low <= open/close)
        df = self._check_ohlc_consistency(df, issues)

        # 5. Adjustment integrity (adjusted_close should exist and be positive)
        df = self._check_adjustments(df, issues)

        # 6. Staleness (last bar should be recent)
        self._check_staleness(df, issues)

        report.issues = issues
        report.rows_after = len(df)
        report.passed = len(issues) == 0

        if issues:
            logger.warning(f"{symbol}: {len(issues)} quality issues found: {issues}")

        return df, report

    def _check_gaps(self, df: pd.DataFrame, issues: list[str]) -> pd.DataFrame:
        """Check for large date gaps."""
        if "date" not in df.columns or len(df) < 2:
            return df
        dates = pd.to_datetime(df["date"]).sort_values()
        gaps = dates.diff().dt.days
        large_gaps = gaps[gaps > self._max_gap_days]
        if not large_gaps.empty:
            issues.append(f"Found {len(large_gaps)} gaps > {self._max_gap_days} days")
        return df

    def _check_negative_prices(self, df: pd.DataFrame, issues: list[str]) -> pd.DataFrame:
        """Remove rows with negative prices."""
        price_cols = ["open", "high", "low", "close"]
        available = [c for c in price_cols if c in df.columns]
        mask = (df[available] > 0).all(axis=1)
        bad_count = (~mask).sum()
        if bad_count > 0:
            issues.append(f"Removed {bad_count} rows with negative/zero prices")
            df = df[mask]
        return df

    def _check_volume(self, df: pd.DataFrame, issues: list[str]) -> pd.DataFrame:
        """Remove rows with zero or negative volume."""
        if "volume" not in df.columns:
            return df
        mask = df["volume"] > 0
        bad_count = (~mask).sum()
        if bad_count > 0:
            issues.append(f"Removed {bad_count} rows with zero/negative volume")
            df = df[mask]
        return df

    def _check_ohlc_consistency(self, df: pd.DataFrame, issues: list[str]) -> pd.DataFrame:
        """Check OHLC relationships: high >= low, high >= open/close, low <= open/close."""
        required = {"open", "high", "low", "close"}
        if not required.issubset(df.columns):
            return df

        inconsistent = (
            (df["high"] < df["low"])
            | (df["high"] < df["open"])
            | (df["high"] < df["close"])
            | (df["low"] > df["open"])
            | (df["low"] > df["close"])
        )
        bad_count = inconsistent.sum()
        if bad_count > 0:
            issues.append(f"Removed {bad_count} rows with OHLC inconsistency")
            df = df[~inconsistent]
        return df

    def _check_adjustments(self, df: pd.DataFrame, issues: list[str]) -> pd.DataFrame:
        """Verify adjusted_close exists and is positive."""
        if "adjusted_close" not in df.columns:
            issues.append("Missing adjusted_close column")
            return df
        mask = df["adjusted_close"] > 0
        bad_count = (~mask).sum()
        if bad_count > 0:
            issues.append(f"Removed {bad_count} rows with invalid adjusted_close")
            df = df[mask]
        return df

    def _check_staleness(self, df: pd.DataFrame, issues: list[str]) -> None:
        """Check if the most recent bar is stale."""
        if "date" not in df.columns or df.empty:
            return
        last_date = pd.to_datetime(df["date"]).max().date()
        today = date.today()
        delta = (today - last_date).days
        # Allow for weekends (up to 3 days is normal for Friday data checked on Monday)
        if delta > self._staleness_days + 3:
            issues.append(f"Data is {delta} days stale (last: {last_date})")
