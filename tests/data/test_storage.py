"""Tests for DataStore - SQLite + Parquet storage layer."""

import pytest
from datetime import date
from pathlib import Path
import tempfile
import shutil
import pandas as pd
import sqlite3

from serenity.platform.data.storage import DataStore


def create_sample_bars(symbol: str = "TEST", num_bars: int = 10) -> pd.DataFrame:
    """Create sample OHLCV data for testing."""
    dates = pd.date_range(start="2023-01-01", periods=num_bars, freq="D")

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
def temp_data_dir():
    """Create temporary directory for data storage."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    # Cleanup
    shutil.rmtree(temp_dir)


@pytest.fixture
def data_store(temp_data_dir):
    """Create DataStore instance for testing."""
    clean_dir = temp_data_dir / "clean"
    db_path = temp_data_dir / "serenity.db"
    return DataStore(clean_dir=clean_dir, db_path=db_path)


# ============================================================================
# Initialization Tests
# ============================================================================


class TestInitialization:
    """Test DataStore initialization and setup."""

    def test_initialization_creates_directories(self, temp_data_dir):
        """Initialization creates required directories."""
        clean_dir = temp_data_dir / "clean"
        db_path = temp_data_dir / "db" / "serenity.db"

        assert not clean_dir.exists()
        assert not db_path.parent.exists()

        store = DataStore(clean_dir=clean_dir, db_path=db_path)

        assert clean_dir.exists()
        assert db_path.parent.exists()
        assert db_path.exists()

    def test_initialization_creates_schema(self, data_store):
        """Initialization creates database schema."""
        # Check that tables exist
        with sqlite3.connect(data_store._db_path) as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            tables = {row[0] for row in cursor.fetchall()}

        expected_tables = {
            "market_data_meta",
            "trades",
            "positions",
            "portfolio_snapshots",
            "strategy_metrics",
            "kill_switch_events",
        }

        assert expected_tables.issubset(tables)


# ============================================================================
# Parquet Operations Tests
# ============================================================================


class TestParquetOperations:
    """Test Parquet file read/write operations."""

    def test_write_bars_creates_file(self, data_store):
        """write_bars creates Parquet file."""
        df = create_sample_bars("AAPL", num_bars=10)

        data_store.write_bars("AAPL", df)

        # File should exist
        expected_path = data_store._clean_dir / "AAPL.parquet"
        assert expected_path.exists()

    def test_write_bars_updates_metadata(self, data_store):
        """write_bars updates metadata in SQLite."""
        df = create_sample_bars("MSFT", num_bars=20)

        data_store.write_bars("MSFT", df)

        metadata = data_store.get_metadata("MSFT")
        assert metadata is not None
        assert metadata["symbol"] == "MSFT"
        assert metadata["bar_count"] == 20
        assert metadata["first_date"] == "2023-01-01"

    def test_write_empty_dataframe_does_nothing(self, data_store):
        """write_bars with empty DataFrame does nothing."""
        df = pd.DataFrame()

        data_store.write_bars("EMPTY", df)

        # No file created
        assert not (data_store._clean_dir / "EMPTY.parquet").exists()
        # No metadata
        assert data_store.get_metadata("EMPTY") is None

    def test_read_bars_returns_data(self, data_store):
        """read_bars returns saved data."""
        original = create_sample_bars("GOOGL", num_bars=15)
        data_store.write_bars("GOOGL", original)

        loaded = data_store.read_bars("GOOGL")

        assert len(loaded) == 15
        assert "symbol" in loaded.columns
        assert "close" in loaded.columns
        pd.testing.assert_frame_equal(loaded, original)

    def test_read_bars_nonexistent_returns_empty(self, data_store):
        """read_bars for non-existent symbol returns empty DataFrame."""
        result = data_store.read_bars("NONEXISTENT")

        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_has_symbol_true_when_exists(self, data_store):
        """has_symbol returns True for existing symbol."""
        df = create_sample_bars("TSLA")
        data_store.write_bars("TSLA", df)

        assert data_store.has_symbol("TSLA") is True

    def test_has_symbol_false_when_missing(self, data_store):
        """has_symbol returns False for missing symbol."""
        assert data_store.has_symbol("MISSING") is False

    def test_list_symbols_returns_all(self, data_store):
        """list_symbols returns all saved symbols."""
        symbols = ["AAPL", "MSFT", "GOOGL", "AMZN"]

        for symbol in symbols:
            df = create_sample_bars(symbol)
            data_store.write_bars(symbol, df)

        result = data_store.list_symbols()

        assert sorted(result) == sorted(symbols)

    def test_list_symbols_empty_when_none(self, data_store):
        """list_symbols returns empty list when no data."""
        result = data_store.list_symbols()

        assert result == []

    def test_write_overwrites_existing(self, data_store):
        """write_bars overwrites existing data."""
        # Write initial data
        df1 = create_sample_bars("NVDA", num_bars=10)
        data_store.write_bars("NVDA", df1)

        # Overwrite with new data
        df2 = create_sample_bars("NVDA", num_bars=20)
        data_store.write_bars("NVDA", df2)

        # Should have new data
        loaded = data_store.read_bars("NVDA")
        assert len(loaded) == 20


# ============================================================================
# Metadata Tests
# ============================================================================


class TestMetadata:
    """Test metadata operations."""

    def test_get_metadata_returns_dict(self, data_store):
        """get_metadata returns metadata dictionary."""
        df = create_sample_bars("META", num_bars=30)
        data_store.write_bars("META", df)

        metadata = data_store.get_metadata("META")

        assert isinstance(metadata, dict)
        assert "symbol" in metadata
        assert "first_date" in metadata
        assert "last_date" in metadata
        assert "bar_count" in metadata
        assert "last_updated" in metadata

    def test_get_metadata_none_when_missing(self, data_store):
        """get_metadata returns None for non-existent symbol."""
        metadata = data_store.get_metadata("MISSING")

        assert metadata is None

    def test_metadata_tracks_date_range(self, data_store):
        """Metadata correctly tracks first and last dates."""
        dates = pd.date_range(start="2020-01-01", end="2020-12-31", freq="D")
        df = pd.DataFrame({
            "symbol": "DATETEST",
            "date": dates,
            "open": 100.0,
            "high": 102.0,
            "low": 98.0,
            "close": 101.0,
            "volume": 1000000,
            "adjusted_close": 101.0,
        })

        data_store.write_bars("DATETEST", df)

        metadata = data_store.get_metadata("DATETEST")
        assert metadata["first_date"] == "2020-01-01"
        assert metadata["last_date"] == "2020-12-31"


# ============================================================================
# Trade Operations Tests
# ============================================================================


class TestTradeOperations:
    """Test trade save/load operations."""

    def test_save_trades_stores_data(self, data_store):
        """save_trades stores trades in database."""
        trades_df = pd.DataFrame({
            "trade_id": ["t1", "t2"],
            "strategy": ["test_strategy", "test_strategy"],
            "symbol": ["AAPL", "MSFT"],
            "direction": ["LONG", "LONG"],
            "entry_date": ["2023-01-03", "2023-01-05"],
            "entry_price": [100.0, 200.0],
            "exit_date": ["2023-01-10", "2023-01-12"],
            "exit_price": [105.0, 195.0],
            "stop_price": [95.0, 190.0],
            "target_price": [110.0, 210.0],
            "shares": [100, 50],
            "risk_amount": [500.0, 500.0],
            "r_multiple": [1.0, -1.0],
            "pnl": [500.0, -250.0],
            "pnl_pct": [5.0, -2.5],
            "exit_reason": ["TARGET_HIT", "STOP_HIT"],
            "holding_days": [7, 7],
            "source": ["backtest", "backtest"],
        })

        data_store.save_trades(trades_df)

        # Verify trades were saved
        loaded = data_store.load_trades(source="backtest")
        assert len(loaded) == 2

    def test_save_empty_trades_does_nothing(self, data_store):
        """save_trades with empty DataFrame does nothing."""
        empty_df = pd.DataFrame()

        data_store.save_trades(empty_df)

        # Should have no trades
        loaded = data_store.load_trades()
        assert len(loaded) == 0

    def test_load_trades_filters_by_strategy(self, data_store):
        """load_trades filters by strategy name."""
        trades_df = pd.DataFrame({
            "trade_id": ["t1", "t2", "t3"],
            "strategy": ["strategy_a", "strategy_b", "strategy_a"],
            "symbol": ["A", "B", "C"],
            "direction": ["LONG", "LONG", "LONG"],
            "entry_date": ["2023-01-01", "2023-01-02", "2023-01-03"],
            "entry_price": [100.0, 100.0, 100.0],
            "exit_date": ["2023-01-05", "2023-01-06", "2023-01-07"],
            "exit_price": [105.0, 105.0, 105.0],
            "stop_price": [95.0, 95.0, 95.0],
            "target_price": [110.0, 110.0, 110.0],
            "shares": [100, 100, 100],
            "risk_amount": [500.0, 500.0, 500.0],
            "r_multiple": [1.0, 1.0, 1.0],
            "pnl": [500.0, 500.0, 500.0],
            "pnl_pct": [5.0, 5.0, 5.0],
            "exit_reason": ["TARGET_HIT", "TARGET_HIT", "TARGET_HIT"],
            "holding_days": [4, 4, 4],
            "source": ["backtest", "backtest", "backtest"],
        })

        data_store.save_trades(trades_df)

        # Load only strategy_a trades
        loaded = data_store.load_trades(strategy="strategy_a", source="backtest")
        assert len(loaded) == 2
        assert all(loaded["strategy"] == "strategy_a")

    def test_load_trades_filters_by_source(self, data_store):
        """load_trades filters by source."""
        trades_df = pd.DataFrame({
            "trade_id": ["t1", "t2"],
            "strategy": ["test", "test"],
            "symbol": ["A", "B"],
            "direction": ["LONG", "LONG"],
            "entry_date": ["2023-01-01", "2023-01-02"],
            "entry_price": [100.0, 100.0],
            "exit_date": ["2023-01-05", "2023-01-06"],
            "exit_price": [105.0, 105.0],
            "stop_price": [95.0, 95.0],
            "target_price": [110.0, 110.0],
            "shares": [100, 100],
            "risk_amount": [500.0, 500.0],
            "r_multiple": [1.0, 1.0],
            "pnl": [500.0, 500.0],
            "pnl_pct": [5.0, 5.0],
            "exit_reason": ["TARGET_HIT", "TARGET_HIT"],
            "holding_days": [4, 4],
            "source": ["live", "backtest"],
        })

        data_store.save_trades(trades_df)

        # Load only backtest trades
        loaded = data_store.load_trades(source="backtest")
        assert len(loaded) == 1
        assert loaded.iloc[0]["source"] == "backtest"


# ============================================================================
# Snapshot Operations Tests
# ============================================================================


class TestSnapshotOperations:
    """Test portfolio snapshot operations."""

    def test_save_snapshot_stores_data(self, data_store):
        """save_snapshot stores snapshot in database."""
        snapshot = {
            "snapshot_date": "2023-01-15",
            "source": "backtest",
            "total_equity": 10500.0,
            "open_positions_count": 2,
            "total_heat_r": 3.5,
            "drawdown_from_peak_pct": 2.5,
            "peak_equity": 10750.0,
        }

        data_store.save_snapshot(snapshot)

        # Verify snapshot saved
        snapshots = data_store.load_snapshots(source="backtest")
        assert len(snapshots) == 1
        assert snapshots.iloc[0]["total_equity"] == 10500.0

    def test_save_snapshot_replaces_existing(self, data_store):
        """save_snapshot replaces existing snapshot for same date."""
        snapshot1 = {
            "snapshot_date": "2023-01-15",
            "source": "backtest",
            "total_equity": 10000.0,
            "open_positions_count": 1,
            "total_heat_r": 2.0,
            "drawdown_from_peak_pct": 0.0,
            "peak_equity": 10000.0,
        }

        snapshot2 = {
            "snapshot_date": "2023-01-15",
            "source": "backtest",
            "total_equity": 11000.0,
            "open_positions_count": 2,
            "total_heat_r": 3.0,
            "drawdown_from_peak_pct": 1.0,
            "peak_equity": 11000.0,
        }

        data_store.save_snapshot(snapshot1)
        data_store.save_snapshot(snapshot2)

        # Should only have one snapshot (replaced)
        snapshots = data_store.load_snapshots(source="backtest")
        assert len(snapshots) == 1
        assert snapshots.iloc[0]["total_equity"] == 11000.0

    def test_load_snapshots_orders_by_date(self, data_store):
        """load_snapshots returns snapshots ordered by date."""
        dates = ["2023-01-05", "2023-01-01", "2023-01-03"]

        for d in dates:
            snapshot = {
                "snapshot_date": d,
                "source": "backtest",
                "total_equity": 10000.0,
                "open_positions_count": 0,
                "total_heat_r": 0.0,
                "drawdown_from_peak_pct": 0.0,
                "peak_equity": 10000.0,
            }
            data_store.save_snapshot(snapshot)

        snapshots = data_store.load_snapshots(source="backtest")

        # Should be sorted
        assert len(snapshots) == 3
        assert snapshots.iloc[0]["snapshot_date"] == "2023-01-01"
        assert snapshots.iloc[1]["snapshot_date"] == "2023-01-03"
        assert snapshots.iloc[2]["snapshot_date"] == "2023-01-05"

    def test_load_snapshots_filters_by_source(self, data_store):
        """load_snapshots filters by source."""
        snapshot_live = {
            "snapshot_date": "2023-01-01",
            "source": "live",
            "total_equity": 10000.0,
            "open_positions_count": 0,
            "total_heat_r": 0.0,
            "drawdown_from_peak_pct": 0.0,
            "peak_equity": 10000.0,
        }

        snapshot_backtest = {
            "snapshot_date": "2023-01-01",
            "source": "backtest",
            "total_equity": 15000.0,
            "open_positions_count": 1,
            "total_heat_r": 1.0,
            "drawdown_from_peak_pct": 0.0,
            "peak_equity": 15000.0,
        }

        data_store.save_snapshot(snapshot_live)
        data_store.save_snapshot(snapshot_backtest)

        # Load only backtest
        snapshots = data_store.load_snapshots(source="backtest")
        assert len(snapshots) == 1
        assert snapshots.iloc[0]["source"] == "backtest"


# ============================================================================
# Edge Cases Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_write_large_dataframe(self, data_store):
        """write_bars handles large DataFrames."""
        # Create large dataset (1000 bars)
        df = create_sample_bars("LARGE", num_bars=1000)

        data_store.write_bars("LARGE", df)

        loaded = data_store.read_bars("LARGE")
        assert len(loaded) == 1000

    def test_symbol_with_special_characters(self, data_store):
        """Handles symbols with special characters."""
        # Some stocks have dots or hyphens
        df = create_sample_bars("BRK.B")

        data_store.write_bars("BRK.B", df)

        assert data_store.has_symbol("BRK.B")
        loaded = data_store.read_bars("BRK.B")
        assert len(loaded) > 0

    def test_concurrent_writes_same_symbol(self, data_store):
        """Multiple writes to same symbol work correctly."""
        df1 = create_sample_bars("CONC", num_bars=5)
        df2 = create_sample_bars("CONC", num_bars=10)
        df3 = create_sample_bars("CONC", num_bars=15)

        data_store.write_bars("CONC", df1)
        data_store.write_bars("CONC", df2)
        data_store.write_bars("CONC", df3)

        # Should have latest write
        loaded = data_store.read_bars("CONC")
        assert len(loaded) == 15

    def test_empty_snapshots_returns_empty_dataframe(self, data_store):
        """load_snapshots with no data returns empty DataFrame."""
        snapshots = data_store.load_snapshots(source="nonexistent")

        assert isinstance(snapshots, pd.DataFrame)
        assert len(snapshots) == 0

    def test_database_persistence(self, temp_data_dir):
        """Data persists across DataStore instances."""
        clean_dir = temp_data_dir / "clean"
        db_path = temp_data_dir / "serenity.db"

        # Create first instance and write data
        store1 = DataStore(clean_dir=clean_dir, db_path=db_path)
        df = create_sample_bars("PERSIST")
        store1.write_bars("PERSIST", df)

        # Create second instance (simulating restart)
        store2 = DataStore(clean_dir=clean_dir, db_path=db_path)

        # Data should still be there
        assert store2.has_symbol("PERSIST")
        loaded = store2.read_bars("PERSIST")
        assert len(loaded) == 10
