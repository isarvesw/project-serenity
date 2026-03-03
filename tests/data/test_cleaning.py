"""Tests for DataCleaner - quality validation and cleaning."""

import pytest
from datetime import date, timedelta
import pandas as pd

from serenity.platform.data.cleaning import DataCleaner, QualityReport


def create_valid_ohlcv(num_bars: int = 10, start_date: date = date(2023, 1, 3)) -> pd.DataFrame:
    """Create valid OHLCV data for testing."""
    dates = pd.date_range(start=start_date, periods=num_bars, freq="D")
    base_price = 100.0

    df = pd.DataFrame({
        "symbol": "TEST",
        "date": dates,
        "open": base_price,
        "high": base_price * 1.02,
        "low": base_price * 0.98,
        "close": base_price * 1.01,
        "volume": 1000000,
        "adjusted_close": base_price * 1.01,
    })

    return df


# ============================================================================
# Basic Functionality Tests
# ============================================================================


class TestBasicFunctionality:
    """Test basic cleaner initialization and interface."""

    def test_cleaner_initialization(self):
        """Cleaner initializes with default parameters."""
        cleaner = DataCleaner()
        assert cleaner is not None

    def test_cleaner_with_custom_parameters(self):
        """Cleaner accepts custom parameters."""
        cleaner = DataCleaner(max_gap_days=10, staleness_days=7)
        assert cleaner is not None

    def test_valid_data_passes_all_checks(self):
        """Valid data passes all quality checks."""
        # Disable staleness check for this test (use large staleness_days)
        cleaner = DataCleaner(staleness_days=10000)
        df = create_valid_ohlcv()

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert report.passed is True
        assert len(report.issues) == 0
        assert report.rows_before == 10
        assert report.rows_after == 10
        assert len(cleaned) == 10


# ============================================================================
# Gap Detection Tests
# ============================================================================


class TestGapDetection:
    """Test gap detection in date series."""

    def test_no_gaps_passes(self):
        """Consecutive dates pass gap check."""
        # Disable staleness check (focus on gap check only)
        cleaner = DataCleaner(max_gap_days=5, staleness_days=10000)
        df = create_valid_ohlcv()

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert report.passed is True
        assert not any("gaps" in issue for issue in report.issues)

    def test_large_gap_detected(self):
        """Large gap in dates is detected."""
        # Disable staleness check (focus on gap check only)
        cleaner = DataCleaner(max_gap_days=5, staleness_days=10000)

        # Create data with a 10-day gap
        dates_part1 = pd.date_range(start="2023-01-03", periods=3, freq="D")
        dates_part2 = pd.date_range(start="2023-01-16", periods=7, freq="D")
        all_dates = list(dates_part1) + list(dates_part2)

        df = pd.DataFrame({
            "symbol": "TEST",
            "date": all_dates,
            "open": 100.0,
            "high": 102.0,
            "low": 98.0,
            "close": 101.0,
            "volume": 1000000,
            "adjusted_close": 101.0,
        })

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("gaps" in issue for issue in report.issues)

    def test_small_gap_allowed(self):
        """Gaps within threshold are allowed."""
        # Disable staleness check (focus on gap check only)
        cleaner = DataCleaner(max_gap_days=5, staleness_days=10000)

        # Create data with a 3-day gap (within threshold)
        dates_part1 = pd.date_range(start="2023-01-03", periods=2, freq="D")
        dates_part2 = pd.date_range(start="2023-01-08", periods=3, freq="D")
        all_dates = list(dates_part1) + list(dates_part2)

        df = pd.DataFrame({
            "symbol": "TEST",
            "date": all_dates,
            "open": 100.0,
            "high": 102.0,
            "low": 98.0,
            "close": 101.0,
            "volume": 1000000,
            "adjusted_close": 101.0,
        })

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        # Should pass - gap is within threshold
        assert report.passed is True


# ============================================================================
# Negative Price Tests
# ============================================================================


class TestNegativePrices:
    """Test negative/zero price detection and removal."""

    def test_negative_open_removed(self):
        """Rows with negative open price are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[2, "open"] = -10.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("negative/zero prices" in issue for issue in report.issues)
        assert len(cleaned) == 9  # 1 row removed

    def test_zero_close_removed(self):
        """Rows with zero close price are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[5, "close"] = 0.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("negative/zero prices" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_multiple_negative_rows_removed(self):
        """Multiple rows with negative prices are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[1, "high"] = -5.0
        df.loc[3, "low"] = -2.0
        df.loc[7, "close"] = -1.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert len(cleaned) == 7  # 3 rows removed


# ============================================================================
# Volume Tests
# ============================================================================


class TestVolumeChecks:
    """Test volume validation."""

    def test_zero_volume_removed(self):
        """Rows with zero volume are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[4, "volume"] = 0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("zero/negative volume" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_negative_volume_removed(self):
        """Rows with negative volume are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[2, "volume"] = -1000

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("zero/negative volume" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_missing_volume_column_ignored(self):
        """Missing volume column doesn't cause error."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df = df.drop(columns=["volume"])

        # Should not crash, volume check is skipped
        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        # May fail due to other checks, but shouldn't crash
        assert isinstance(report, QualityReport)


# ============================================================================
# OHLC Consistency Tests
# ============================================================================


class TestOHLCConsistency:
    """Test OHLC relationship validation."""

    def test_high_less_than_low_removed(self):
        """Rows where high < low are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[3, "high"] = 90.0
        df.loc[3, "low"] = 95.0  # low > high (invalid)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("OHLC inconsistency" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_high_less_than_open_removed(self):
        """Rows where high < open are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[2, "high"] = 95.0
        df.loc[2, "open"] = 100.0  # open > high (invalid)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("OHLC inconsistency" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_low_greater_than_close_removed(self):
        """Rows where low > close are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[5, "low"] = 105.0
        df.loc[5, "close"] = 100.0  # close < low (invalid)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("OHLC inconsistency" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_multiple_ohlc_violations_removed(self):
        """Multiple OHLC inconsistencies are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[1, "high"] = 90.0
        df.loc[1, "low"] = 95.0
        df.loc[4, "low"] = 110.0
        df.loc[4, "close"] = 100.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert len(cleaned) == 8  # 2 rows removed


# ============================================================================
# Adjustment Integrity Tests
# ============================================================================


class TestAdjustmentIntegrity:
    """Test adjusted_close validation."""

    def test_missing_adjusted_close_column(self):
        """Missing adjusted_close column is flagged."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df = df.drop(columns=["adjusted_close"])

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("Missing adjusted_close" in issue for issue in report.issues)

    def test_negative_adjusted_close_removed(self):
        """Rows with negative adjusted_close are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[3, "adjusted_close"] = -10.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("invalid adjusted_close" in issue for issue in report.issues)
        assert len(cleaned) == 9

    def test_zero_adjusted_close_removed(self):
        """Rows with zero adjusted_close are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()
        df.loc[7, "adjusted_close"] = 0.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert len(cleaned) == 9


# ============================================================================
# Staleness Tests
# ============================================================================


class TestStaleness:
    """Test data staleness detection."""

    def test_recent_data_passes(self):
        """Recent data passes staleness check."""
        cleaner = DataCleaner(staleness_days=1)

        # Create data ending today
        end_date = date.today()
        start_date = end_date - timedelta(days=9)
        df = create_valid_ohlcv(num_bars=10, start_date=start_date)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        # Should pass - last date is today
        assert report.passed is True

    def test_stale_data_flagged(self):
        """Stale data is flagged in report."""
        cleaner = DataCleaner(staleness_days=1)

        # Create data ending 30 days ago (very stale)
        end_date = date.today() - timedelta(days=30)
        start_date = end_date - timedelta(days=9)
        df = create_valid_ohlcv(num_bars=10, start_date=start_date)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("days stale" in issue for issue in report.issues)

    def test_weekend_buffer_allowed(self):
        """Weekend buffer (3 days) is allowed."""
        cleaner = DataCleaner(staleness_days=1)

        # Create data ending 3 days ago (Friday if today is Monday)
        end_date = date.today() - timedelta(days=3)
        start_date = end_date - timedelta(days=9)
        df = create_valid_ohlcv(num_bars=10, start_date=start_date)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        # Should pass - within weekend buffer
        assert report.passed is True


# ============================================================================
# Edge Case Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_dataframe(self):
        """Empty DataFrame is handled gracefully."""
        cleaner = DataCleaner()
        df = pd.DataFrame()

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert any("Empty DataFrame" in issue for issue in report.issues)
        assert report.rows_before == 0
        assert report.rows_after == 0

    def test_single_row_dataframe(self):
        """Single-row DataFrame is handled."""
        # Disable staleness check (focus on edge case handling)
        cleaner = DataCleaner(staleness_days=10000)
        df = create_valid_ohlcv(num_bars=1)

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        # Should pass all checks (gap check needs >= 2 rows)
        assert report.passed is True
        assert len(cleaned) == 1

    def test_all_rows_removed(self):
        """Handle case where all rows are removed."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()

        # Make all rows invalid
        df["close"] = -1.0

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert not report.passed
        assert len(cleaned) == 0
        assert report.rows_after == 0

    def test_quality_report_structure(self):
        """QualityReport contains expected fields."""
        cleaner = DataCleaner()
        df = create_valid_ohlcv()

        cleaned, report = cleaner.validate_and_clean(df, "TEST")

        assert hasattr(report, "symbol")
        assert hasattr(report, "passed")
        assert hasattr(report, "issues")
        assert hasattr(report, "rows_before")
        assert hasattr(report, "rows_after")
        assert report.symbol == "TEST"
        assert isinstance(report.issues, list)
