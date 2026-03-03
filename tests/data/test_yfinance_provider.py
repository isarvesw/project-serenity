"""Tests for YFinanceProvider - Yahoo Finance data fetching."""

import pytest
from datetime import date, timedelta
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
import time

from serenity.platform.data.providers.yfinance_provider import YFinanceProvider


def create_yfinance_response(symbol: str = "AAPL", num_bars: int = 5) -> pd.DataFrame:
    """Create mock yfinance response DataFrame."""
    # YFinance returns data with DatetimeIndex and capital column names
    dates = pd.date_range(start="2023-01-01", periods=num_bars, freq="D")

    df = pd.DataFrame({
        "Open": 100.0,
        "High": 102.0,
        "Low": 98.0,
        "Close": 101.0,
        "Volume": 1000000,
        "Adj Close": 101.0,
    }, index=dates)

    return df


@pytest.fixture
def provider():
    """Create YFinanceProvider instance."""
    return YFinanceProvider(rate_limit_seconds=0.1, max_retries=3, timeout_seconds=10)


# ============================================================================
# Initialization Tests
# ============================================================================


class TestInitialization:
    """Test YFinanceProvider initialization."""

    def test_initialization_with_defaults(self):
        """Provider initializes with default parameters."""
        provider = YFinanceProvider()

        assert provider.name == "yfinance"
        assert provider._rate_limit == 1.0
        assert provider._max_retries == 3
        assert provider._timeout == 30

    def test_initialization_with_custom_params(self):
        """Provider initializes with custom parameters."""
        provider = YFinanceProvider(
            rate_limit_seconds=0.5,
            max_retries=5,
            timeout_seconds=60,
        )

        assert provider._rate_limit == 0.5
        assert provider._max_retries == 5
        assert provider._timeout == 60

    def test_name_property(self, provider):
        """Provider returns correct name."""
        assert provider.name == "yfinance"


# ============================================================================
# Rate Limiting Tests
# ============================================================================


class TestRateLimiting:
    """Test rate limiting functionality."""

    def test_rate_limit_wait_delays_requests(self):
        """Rate limiting delays consecutive requests."""
        provider = YFinanceProvider(rate_limit_seconds=0.2)

        # First request
        start = time.monotonic()
        provider._rate_limit_wait()

        # Second request should wait
        provider._rate_limit_wait()
        elapsed = time.monotonic() - start

        # Should have waited at least 0.2 seconds
        assert elapsed >= 0.2

    def test_rate_limit_does_not_wait_if_enough_time_passed(self):
        """Rate limiting doesn't wait if enough time already elapsed."""
        provider = YFinanceProvider(rate_limit_seconds=0.1)

        # First request
        provider._rate_limit_wait()

        # Wait longer than rate limit
        time.sleep(0.15)

        # Second request should not wait (much)
        start = time.monotonic()
        provider._rate_limit_wait()
        elapsed = time.monotonic() - start

        # Should be nearly instant
        assert elapsed < 0.05


# ============================================================================
# Fetch Daily Bars Tests
# ============================================================================


class TestFetchDailyBars:
    """Test daily bars fetching."""

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_daily_bars_success(self, mock_ticker_class, provider):
        """fetch_daily_bars successfully fetches and normalizes data."""
        # Mock yfinance response
        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response("AAPL", num_bars=5)
        mock_ticker_class.return_value = mock_ticker

        result = provider.fetch_daily_bars("AAPL", date(2023, 1, 1), date(2023, 1, 5))

        # Should return normalized DataFrame
        assert not result.empty
        assert len(result) == 5
        assert "symbol" in result.columns
        assert "date" in result.columns
        assert all(result["symbol"] == "AAPL")

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_daily_bars_empty_response(self, mock_ticker_class, provider):
        """fetch_daily_bars handles empty response from yfinance."""
        mock_ticker = Mock()
        mock_ticker.history.return_value = pd.DataFrame()
        mock_ticker_class.return_value = mock_ticker

        result = provider.fetch_daily_bars("INVALID", date(2023, 1, 1), date(2023, 1, 5))

        assert result.empty

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_daily_bars_retries_on_error(self, mock_ticker_class, provider):
        """fetch_daily_bars retries on failure."""
        mock_ticker = Mock()
        # First 2 attempts fail, 3rd succeeds
        mock_ticker.history.side_effect = [
            Exception("Network error"),
            Exception("Network error"),
            create_yfinance_response("MSFT", num_bars=5),
        ]
        mock_ticker_class.return_value = mock_ticker

        result = provider.fetch_daily_bars("MSFT", date(2023, 1, 1), date(2023, 1, 5))

        # Should eventually succeed
        assert not result.empty
        # Should have tried 3 times
        assert mock_ticker.history.call_count == 3

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_daily_bars_fails_after_max_retries(self, mock_ticker_class):
        """fetch_daily_bars returns empty after max retries."""
        provider = YFinanceProvider(rate_limit_seconds=0.01, max_retries=2)

        mock_ticker = Mock()
        mock_ticker.history.side_effect = Exception("Network error")
        mock_ticker_class.return_value = mock_ticker

        result = provider.fetch_daily_bars("FAIL", date(2023, 1, 1), date(2023, 1, 5))

        # Should return empty after all retries
        assert result.empty
        # Should have tried max_retries times
        assert mock_ticker.history.call_count == 2

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_daily_bars_adjusts_end_date(self, mock_ticker_class, provider):
        """fetch_daily_bars adds 1 day to end_date for yfinance."""
        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response()
        mock_ticker_class.return_value = mock_ticker

        provider.fetch_daily_bars("TEST", date(2023, 1, 1), date(2023, 1, 5))

        # Check that history was called with end_date + 1 day
        call_kwargs = mock_ticker.history.call_args[1]
        assert call_kwargs["end"] == "2023-01-06"  # 2023-01-05 + 1 day

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_daily_bars_passes_timeout(self, mock_ticker_class):
        """fetch_daily_bars passes timeout to yfinance."""
        provider = YFinanceProvider(timeout_seconds=45)

        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response()
        mock_ticker_class.return_value = mock_ticker

        provider.fetch_daily_bars("TEST", date(2023, 1, 1), date(2023, 1, 5))

        # Check timeout was passed
        call_kwargs = mock_ticker.history.call_args[1]
        assert call_kwargs["timeout"] == 45


# ============================================================================
# Fetch Multiple Tests
# ============================================================================


class TestFetchMultiple:
    """Test bulk symbol fetching."""

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_multiple_success(self, mock_ticker_class, provider):
        """fetch_multiple fetches data for all symbols."""
        mock_ticker = Mock()

        def history_side_effect(*args, **kwargs):
            # Return different data based on ticker creation
            if mock_ticker_class.call_count == 1:
                return create_yfinance_response("AAPL")
            elif mock_ticker_class.call_count == 2:
                return create_yfinance_response("MSFT")
            else:
                return create_yfinance_response("GOOGL")

        mock_ticker.history.side_effect = history_side_effect
        mock_ticker_class.return_value = mock_ticker

        symbols = ["AAPL", "MSFT", "GOOGL"]
        result = provider.fetch_multiple(symbols, date(2023, 1, 1), date(2023, 1, 5))

        assert len(result) == 3
        assert "AAPL" in result
        assert "MSFT" in result
        assert "GOOGL" in result

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_multiple_skips_empty_results(self, mock_ticker_class, provider):
        """fetch_multiple skips symbols that return no data."""
        mock_ticker = Mock()

        # AAPL returns data, INVALID returns empty, MSFT returns data
        mock_ticker.history.side_effect = [
            create_yfinance_response("AAPL"),
            pd.DataFrame(),  # Empty for INVALID
            create_yfinance_response("MSFT"),
        ]
        mock_ticker_class.return_value = mock_ticker

        symbols = ["AAPL", "INVALID", "MSFT"]
        result = provider.fetch_multiple(symbols, date(2023, 1, 1), date(2023, 1, 5))

        # Should only have AAPL and MSFT
        assert len(result) == 2
        assert "AAPL" in result
        assert "MSFT" in result
        assert "INVALID" not in result

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_multiple_empty_symbol_list(self, mock_ticker_class, provider):
        """fetch_multiple handles empty symbol list."""
        result = provider.fetch_multiple([], date(2023, 1, 1), date(2023, 1, 5))

        assert result == {}


# ============================================================================
# Normalization Tests
# ============================================================================


class TestNormalization:
    """Test DataFrame normalization."""

    def test_normalize_renames_columns(self, provider):
        """_normalize renames yfinance columns to standard format."""
        yf_df = create_yfinance_response("TEST")

        result = provider._normalize(yf_df, "TEST")

        # Should have lowercase column names
        assert "open" in result.columns
        assert "high" in result.columns
        assert "low" in result.columns
        assert "close" in result.columns
        assert "volume" in result.columns
        assert "adjusted_close" in result.columns

    def test_normalize_adds_symbol_and_date(self, provider):
        """_normalize adds symbol and date columns."""
        yf_df = create_yfinance_response("NVDA")

        result = provider._normalize(yf_df, "NVDA")

        assert "symbol" in result.columns
        assert "date" in result.columns
        assert all(result["symbol"] == "NVDA")

    def test_normalize_resets_index(self, provider):
        """_normalize resets DataFrame index."""
        yf_df = create_yfinance_response()

        result = provider._normalize(yf_df, "TEST")

        # Index should start from 0
        assert result.index[0] == 0
        assert result.index[-1] == len(result) - 1

    def test_normalize_column_order(self, provider):
        """_normalize orders columns correctly."""
        yf_df = create_yfinance_response("TSLA")

        result = provider._normalize(yf_df, "TSLA")

        # Expected column order
        expected_order = ["symbol", "date", "open", "high", "low", "close", "volume", "adjusted_close"]
        actual_order = list(result.columns)

        assert actual_order == expected_order

    def test_normalize_handles_missing_columns(self, provider):
        """_normalize handles DataFrames with missing columns."""
        # Create DataFrame missing 'volume'
        dates = pd.date_range(start="2023-01-01", periods=5, freq="D")
        yf_df = pd.DataFrame({
            "Open": 100.0,
            "High": 102.0,
            "Low": 98.0,
            "Close": 101.0,
            "Adj Close": 101.0,
            # Volume missing
        }, index=dates)

        result = provider._normalize(yf_df, "TEST")

        # Should not crash, volume should be missing
        assert "symbol" in result.columns
        assert "date" in result.columns
        assert "open" in result.columns
        # Volume may or may not be present (handled gracefully)

    def test_normalize_normalizes_datetime_index(self, provider):
        """_normalize normalizes datetime index."""
        # Create DataFrame with time component in index
        dates = pd.date_range(start="2023-01-01 14:30:00", periods=5, freq="D")
        yf_df = pd.DataFrame({
            "Open": 100.0,
            "High": 102.0,
            "Low": 98.0,
            "Close": 101.0,
            "Volume": 1000000,
            "Adj Close": 101.0,
        }, index=dates)

        result = provider._normalize(yf_df, "TEST")

        # Dates should be normalized (no time component)
        assert all(isinstance(d, date) for d in result["date"])


# ============================================================================
# Edge Cases Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_with_future_dates(self, mock_ticker_class, provider):
        """fetch_daily_bars handles future dates."""
        mock_ticker = Mock()
        mock_ticker.history.return_value = pd.DataFrame()  # No data for future
        mock_ticker_class.return_value = mock_ticker

        future_start = date.today() + timedelta(days=30)
        future_end = date.today() + timedelta(days=60)

        result = provider.fetch_daily_bars("TEST", future_start, future_end)

        assert result.empty

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_with_very_old_dates(self, mock_ticker_class, provider):
        """fetch_daily_bars handles very old dates."""
        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response("OLD", num_bars=252)
        mock_ticker_class.return_value = mock_ticker

        # 20 years ago
        old_start = date(2003, 1, 1)
        old_end = date(2003, 12, 31)

        result = provider.fetch_daily_bars("OLD", old_start, old_end)

        assert not result.empty

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_single_day(self, mock_ticker_class, provider):
        """fetch_daily_bars handles single day request."""
        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response("TEST", num_bars=1)
        mock_ticker_class.return_value = mock_ticker

        single_day = date(2023, 1, 15)
        result = provider.fetch_daily_bars("TEST", single_day, single_day)

        # Should handle single day
        assert not result.empty

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_symbol_with_special_characters(self, mock_ticker_class, provider):
        """fetch_daily_bars handles symbols with special characters."""
        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response("BRK.B")
        mock_ticker_class.return_value = mock_ticker

        result = provider.fetch_daily_bars("BRK.B", date(2023, 1, 1), date(2023, 1, 5))

        assert not result.empty
        assert all(result["symbol"] == "BRK.B")

    def test_normalize_does_not_modify_original(self, provider):
        """_normalize does not modify original DataFrame."""
        original = create_yfinance_response("TEST")
        original_cols = list(original.columns)

        provider._normalize(original, "TEST")

        # Original should be unchanged
        assert list(original.columns) == original_cols
        assert "symbol" not in original.columns

    @patch('serenity.data.providers.yfinance_provider.yf.Ticker')
    def test_fetch_respects_rate_limiting(self, mock_ticker_class):
        """fetch_daily_bars respects rate limiting between requests."""
        provider = YFinanceProvider(rate_limit_seconds=0.2)

        mock_ticker = Mock()
        mock_ticker.history.return_value = create_yfinance_response()
        mock_ticker_class.return_value = mock_ticker

        start = time.monotonic()

        # Make 3 requests
        provider.fetch_daily_bars("A", date(2023, 1, 1), date(2023, 1, 5))
        provider.fetch_daily_bars("B", date(2023, 1, 1), date(2023, 1, 5))
        provider.fetch_daily_bars("C", date(2023, 1, 1), date(2023, 1, 5))

        elapsed = time.monotonic() - start

        # Should have taken at least 0.4 seconds (2 waits of 0.2s each)
        assert elapsed >= 0.4
