"""Tests for DataService - unified data query API."""

import pytest
from datetime import date
from unittest.mock import Mock, MagicMock
import pandas as pd

from serenity.platform.data.serving import DataService
from serenity.platform.data.cleaning import QualityReport


def create_sample_bars(symbol: str = "TEST", start_date: date = date(2023, 1, 1), num_bars: int = 10) -> pd.DataFrame:
    """Create sample OHLCV data for testing."""
    dates = pd.date_range(start=start_date, periods=num_bars, freq="D")

    df = pd.DataFrame({
        "symbol": symbol,
        "date": dates,
        "open": 100.0,
        "high": 102.0,
        "low": 98.0,
        "close": 101.0,
        "volume": 1000000,
        "adjusted_close": 101.0,
    })

    return df


@pytest.fixture
def mock_provider():
    """Mock DataProvider."""
    provider = Mock()
    provider.fetch_daily_bars = MagicMock()
    return provider


@pytest.fixture
def mock_store():
    """Mock DataStore."""
    store = Mock()
    store.read_bars = MagicMock()
    store.write_bars = MagicMock()
    store.has_symbol = MagicMock()
    store.list_symbols = MagicMock()
    store.get_metadata = MagicMock()
    return store


@pytest.fixture
def mock_cleaner():
    """Mock DataCleaner."""
    cleaner = Mock()
    cleaner.validate_and_clean = MagicMock()
    return cleaner


@pytest.fixture
def data_service(mock_provider, mock_store, mock_cleaner):
    """Create DataService with mocked dependencies."""
    return DataService(
        provider=mock_provider,
        store=mock_store,
        cleaner=mock_cleaner,
    )


# ============================================================================
# Initialization Tests
# ============================================================================


class TestInitialization:
    """Test DataService initialization."""

    def test_initialization_with_all_dependencies(self, mock_provider, mock_store, mock_cleaner):
        """DataService initializes with all dependencies."""
        service = DataService(
            provider=mock_provider,
            store=mock_store,
            cleaner=mock_cleaner,
        )

        assert service is not None

    def test_initialization_creates_default_cleaner(self, mock_provider, mock_store):
        """DataService creates default DataCleaner if not provided."""
        service = DataService(
            provider=mock_provider,
            store=mock_store,
        )

        assert service._cleaner is not None


# ============================================================================
# Get Bars Tests
# ============================================================================


class TestGetBars:
    """Test get_bars method."""

    def test_get_bars_reads_from_store(self, data_service, mock_store):
        """get_bars reads data from store."""
        mock_store.read_bars.return_value = create_sample_bars("AAPL")

        result = data_service.get_bars("AAPL")

        mock_store.read_bars.assert_called_once_with("AAPL")
        assert len(result) > 0

    def test_get_bars_returns_empty_when_no_data(self, data_service, mock_store):
        """get_bars returns empty DataFrame when symbol not found."""
        mock_store.read_bars.return_value = pd.DataFrame()

        result = data_service.get_bars("MISSING")

        assert result.empty

    def test_get_bars_filters_by_start_date(self, data_service, mock_store):
        """get_bars filters data by start_date."""
        # Data from Jan 1-10
        df = create_sample_bars("TEST", start_date=date(2023, 1, 1), num_bars=10)
        mock_store.read_bars.return_value = df

        # Request from Jan 5 onwards
        result = data_service.get_bars("TEST", start_date=date(2023, 1, 5))

        # Should only have Jan 5-10 (6 days)
        assert len(result) == 6
        assert result.iloc[0]["date"] >= date(2023, 1, 5)

    def test_get_bars_filters_by_end_date(self, data_service, mock_store):
        """get_bars filters data by end_date."""
        df = create_sample_bars("TEST", start_date=date(2023, 1, 1), num_bars=10)
        mock_store.read_bars.return_value = df

        # Request up to Jan 5
        result = data_service.get_bars("TEST", end_date=date(2023, 1, 5))

        # Should only have Jan 1-5 (5 days)
        assert len(result) == 5
        assert result.iloc[-1]["date"] <= date(2023, 1, 5)

    def test_get_bars_filters_by_date_range(self, data_service, mock_store):
        """get_bars filters by both start and end dates."""
        df = create_sample_bars("TEST", start_date=date(2023, 1, 1), num_bars=20)
        mock_store.read_bars.return_value = df

        # Request Jan 5-10 only
        result = data_service.get_bars(
            "TEST",
            start_date=date(2023, 1, 5),
            end_date=date(2023, 1, 10),
        )

        # Should have 6 days (5, 6, 7, 8, 9, 10)
        assert len(result) == 6
        assert result.iloc[0]["date"] == date(2023, 1, 5)
        assert result.iloc[-1]["date"] == date(2023, 1, 10)

    def test_get_bars_resets_index(self, data_service, mock_store):
        """get_bars returns DataFrame with reset index."""
        df = create_sample_bars("TEST")
        mock_store.read_bars.return_value = df

        result = data_service.get_bars("TEST")

        # Index should start from 0
        assert result.index[0] == 0


# ============================================================================
# Get Multi Bars Tests
# ============================================================================


class TestGetMultiBars:
    """Test get_multi_bars method."""

    def test_get_multi_bars_returns_dict(self, data_service, mock_store):
        """get_multi_bars returns dictionary of DataFrames."""
        symbols = ["AAPL", "MSFT", "GOOGL"]

        # Mock store to have all symbols
        mock_store.has_symbol.return_value = True
        mock_store.read_bars.side_effect = lambda s: create_sample_bars(s)

        result = data_service.get_multi_bars(symbols)

        assert isinstance(result, dict)
        assert len(result) == 3
        assert "AAPL" in result
        assert "MSFT" in result
        assert "GOOGL" in result

    def test_get_multi_bars_skips_missing_symbols(self, data_service, mock_store):
        """get_multi_bars skips symbols not in store."""
        symbols = ["AAPL", "MISSING", "MSFT"]

        # Only AAPL and MSFT exist
        mock_store.has_symbol.side_effect = lambda s: s != "MISSING"
        mock_store.read_bars.side_effect = lambda s: create_sample_bars(s)

        result = data_service.get_multi_bars(symbols)

        assert len(result) == 2
        assert "AAPL" in result
        assert "MSFT" in result
        assert "MISSING" not in result

    def test_get_multi_bars_applies_date_filters(self, data_service, mock_store):
        """get_multi_bars applies date filters to all symbols."""
        symbols = ["AAPL", "MSFT"]

        mock_store.has_symbol.return_value = True
        mock_store.read_bars.side_effect = lambda s: create_sample_bars(
            s, start_date=date(2023, 1, 1), num_bars=20
        )

        result = data_service.get_multi_bars(
            symbols,
            start_date=date(2023, 1, 5),
            end_date=date(2023, 1, 10),
        )

        # Each symbol should have filtered data
        for symbol, df in result.items():
            assert len(df) == 6  # 6 days in range
            assert df.iloc[0]["date"] == date(2023, 1, 5)


# ============================================================================
# Ingest Tests
# ============================================================================


class TestIngest:
    """Test data ingestion."""

    def test_ingest_fetches_cleans_and_stores(self, data_service, mock_provider, mock_store, mock_cleaner):
        """ingest fetches from provider, cleans, and stores data."""
        # Mock provider returns data
        fetched_df = create_sample_bars("NVDA")
        mock_provider.fetch_daily_bars.return_value = fetched_df

        # Mock cleaner passes data through
        mock_cleaner.validate_and_clean.return_value = (
            fetched_df,
            QualityReport(symbol="NVDA", passed=True, rows_before=10, rows_after=10),
        )

        success = data_service.ingest("NVDA", date(2023, 1, 1), date(2023, 1, 10))

        # Should have called all components
        mock_provider.fetch_daily_bars.assert_called_once()
        mock_cleaner.validate_and_clean.assert_called_once()
        mock_store.write_bars.assert_called_once_with("NVDA", fetched_df)
        assert success is True

    def test_ingest_returns_false_when_no_data_fetched(self, data_service, mock_provider):
        """ingest returns False when provider returns no data."""
        mock_provider.fetch_daily_bars.return_value = pd.DataFrame()

        success = data_service.ingest("MISSING", date(2023, 1, 1), date(2023, 1, 10))

        assert success is False

    def test_ingest_returns_false_when_all_data_cleaned_out(
        self, data_service, mock_provider, mock_cleaner
    ):
        """ingest returns False when cleaner removes all data."""
        # Provider returns data
        mock_provider.fetch_daily_bars.return_value = create_sample_bars("BAD")

        # But cleaner removes everything
        mock_cleaner.validate_and_clean.return_value = (
            pd.DataFrame(),
            QualityReport(
                symbol="BAD",
                passed=False,
                issues=["All rows removed"],
                rows_before=10,
                rows_after=0,
            ),
        )

        success = data_service.ingest("BAD", date(2023, 1, 1), date(2023, 1, 10))

        assert success is False

    def test_ingest_does_not_store_when_cleaning_fails(
        self, data_service, mock_provider, mock_cleaner, mock_store
    ):
        """ingest does not store data when cleaning removes everything."""
        mock_provider.fetch_daily_bars.return_value = create_sample_bars("BAD")
        mock_cleaner.validate_and_clean.return_value = (
            pd.DataFrame(),
            QualityReport(symbol="BAD", passed=False, rows_before=10, rows_after=0),
        )

        data_service.ingest("BAD", date(2023, 1, 1), date(2023, 1, 10))

        # write_bars should NOT be called
        mock_store.write_bars.assert_not_called()


# ============================================================================
# Ingest Multiple Tests
# ============================================================================


class TestIngestMultiple:
    """Test bulk ingestion."""

    def test_ingest_multiple_processes_all_symbols(
        self, data_service, mock_provider, mock_cleaner, mock_store
    ):
        """ingest_multiple processes all provided symbols."""
        symbols = ["AAPL", "MSFT", "GOOGL"]

        # Mock successful fetch and clean for all
        mock_provider.fetch_daily_bars.side_effect = lambda s, sd, ed: create_sample_bars(s)
        mock_cleaner.validate_and_clean.side_effect = lambda df, s: (
            df,
            QualityReport(symbol=s, passed=True, rows_before=10, rows_after=10),
        )

        results = data_service.ingest_multiple(symbols, date(2023, 1, 1), date(2023, 1, 10))

        assert len(results) == 3
        assert all(results.values())  # All should succeed

    def test_ingest_multiple_tracks_individual_failures(
        self, data_service, mock_provider, mock_cleaner
    ):
        """ingest_multiple tracks success/failure per symbol."""
        symbols = ["GOOD", "BAD", "UGLY"]

        def fetch_side_effect(symbol, sd, ed):
            if symbol == "BAD":
                return pd.DataFrame()  # No data
            return create_sample_bars(symbol)

        mock_provider.fetch_daily_bars.side_effect = fetch_side_effect
        mock_cleaner.validate_and_clean.side_effect = lambda df, s: (
            df,
            QualityReport(symbol=s, passed=True, rows_before=10, rows_after=10),
        )

        results = data_service.ingest_multiple(symbols, date(2023, 1, 1), date(2023, 1, 10))

        assert results["GOOD"] is True
        assert results["BAD"] is False  # Failed to fetch
        assert results["UGLY"] is True


# ============================================================================
# Available Symbols Tests
# ============================================================================


class TestAvailableSymbols:
    """Test available_symbols method."""

    def test_available_symbols_returns_list(self, data_service, mock_store):
        """available_symbols returns list from store."""
        mock_store.list_symbols.return_value = ["AAPL", "MSFT", "GOOGL"]

        result = data_service.available_symbols()

        assert result == ["AAPL", "MSFT", "GOOGL"]
        mock_store.list_symbols.assert_called_once()

    def test_available_symbols_empty_when_no_data(self, data_service, mock_store):
        """available_symbols returns empty list when no data."""
        mock_store.list_symbols.return_value = []

        result = data_service.available_symbols()

        assert result == []


# ============================================================================
# Get Metadata Tests
# ============================================================================


class TestGetMetadata:
    """Test get_metadata method."""

    def test_get_metadata_returns_dict(self, data_service, mock_store):
        """get_metadata returns metadata dictionary."""
        expected = {
            "symbol": "TSLA",
            "first_date": "2023-01-01",
            "last_date": "2023-12-31",
            "bar_count": 252,
            "last_updated": "2024-01-01",
        }
        mock_store.get_metadata.return_value = expected

        result = data_service.get_metadata("TSLA")

        assert result == expected
        mock_store.get_metadata.assert_called_once_with("TSLA")

    def test_get_metadata_none_when_missing(self, data_service, mock_store):
        """get_metadata returns None for non-existent symbol."""
        mock_store.get_metadata.return_value = None

        result = data_service.get_metadata("MISSING")

        assert result is None


# ============================================================================
# Edge Cases Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_get_bars_with_dataframe_without_date_column(self, data_service, mock_store):
        """get_bars handles DataFrame without date column."""
        df = pd.DataFrame({
            "symbol": "TEST",
            "close": [100.0, 101.0, 102.0],
        })
        mock_store.read_bars.return_value = df

        result = data_service.get_bars("TEST")

        # Should return data without crashing
        assert len(result) == 3

    def test_get_multi_bars_with_empty_symbol_list(self, data_service):
        """get_multi_bars handles empty symbol list."""
        result = data_service.get_multi_bars([])

        assert result == {}

    def test_ingest_with_very_old_dates(self, data_service, mock_provider, mock_cleaner):
        """ingest handles very old date ranges."""
        # Test with dates from 20 years ago
        old_start = date(2003, 1, 1)
        old_end = date(2003, 12, 31)

        mock_provider.fetch_daily_bars.return_value = create_sample_bars(
            "OLD", start_date=old_start, num_bars=252
        )
        mock_cleaner.validate_and_clean.side_effect = lambda df, s: (
            df,
            QualityReport(symbol=s, passed=True, rows_before=252, rows_after=252),
        )

        success = data_service.ingest("OLD", old_start, old_end)

        assert success is True
