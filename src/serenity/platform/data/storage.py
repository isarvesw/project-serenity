"""SQLite + Parquet storage layer for market data and trading state."""

from __future__ import annotations

import logging
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# --- SQLite Schema ---

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS market_data_meta (
    symbol TEXT PRIMARY KEY,
    first_date DATE,
    last_date DATE,
    bar_count INTEGER,
    last_updated TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trades (
    trade_id TEXT PRIMARY KEY,
    strategy TEXT NOT NULL,
    symbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    entry_date DATE,
    entry_price REAL,
    exit_date DATE,
    exit_price REAL,
    stop_price REAL,
    target_price REAL,
    shares INTEGER,
    risk_amount REAL,
    r_multiple REAL,
    pnl REAL,
    pnl_pct REAL,
    exit_reason TEXT,
    holding_days INTEGER,
    source TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_trades_strategy ON trades(strategy);
CREATE INDEX IF NOT EXISTS idx_trades_entry_date ON trades(entry_date);

CREATE TABLE IF NOT EXISTS positions (
    position_id TEXT PRIMARY KEY,
    strategy TEXT,
    symbol TEXT,
    direction TEXT,
    entry_date DATE,
    entry_price REAL,
    shares INTEGER,
    stop_price REAL,
    target_price REAL,
    risk_amount REAL,
    current_stop REAL,
    status TEXT,
    source TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    snapshot_date DATE,
    source TEXT,
    total_equity REAL,
    open_positions_count INTEGER,
    total_heat_r REAL,
    drawdown_from_peak_pct REAL,
    peak_equity REAL,
    PRIMARY KEY (snapshot_date, source)
);

CREATE TABLE IF NOT EXISTS strategy_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy TEXT,
    computed_date DATE,
    source TEXT,
    trade_count INTEGER,
    expectancy_r REAL,
    profit_factor REAL,
    win_rate REAL,
    max_drawdown_pct REAL,
    sharpe_ratio REAL,
    UNIQUE(strategy, computed_date, source)
);

CREATE TABLE IF NOT EXISTS kill_switch_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy TEXT,
    triggered_date DATE,
    reason TEXT,
    metrics_json TEXT,
    resolved_date DATE
);
"""


class DataStore:
    """Manages Parquet file storage for OHLCV data and SQLite for metadata/trades."""

    def __init__(self, clean_dir: str | Path, db_path: str | Path):
        self._clean_dir = Path(clean_dir)
        self._db_path = Path(db_path)
        self._clean_dir.mkdir(parents=True, exist_ok=True)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.executescript(SCHEMA_SQL)

    def _get_conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    # --- Parquet operations ---

    def write_bars(self, symbol: str, df: pd.DataFrame) -> None:
        """Write OHLCV DataFrame to Parquet file and update metadata."""
        if df.empty:
            return
        path = self._clean_dir / f"{symbol}.parquet"
        df.to_parquet(path, index=False)

        # Update metadata
        dates = pd.to_datetime(df["date"])
        with self._get_conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO market_data_meta
                   (symbol, first_date, last_date, bar_count, last_updated)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    symbol,
                    dates.min().date().isoformat(),
                    dates.max().date().isoformat(),
                    len(df),
                    datetime.now().isoformat(),
                ),
            )

    def read_bars(self, symbol: str) -> pd.DataFrame:
        """Read OHLCV data from Parquet file."""
        path = self._clean_dir / f"{symbol}.parquet"
        if not path.exists():
            return pd.DataFrame()
        return pd.read_parquet(path)

    def has_symbol(self, symbol: str) -> bool:
        """Check if data exists for a symbol."""
        return (self._clean_dir / f"{symbol}.parquet").exists()

    def list_symbols(self) -> list[str]:
        """List all symbols with stored data."""
        return sorted(p.stem for p in self._clean_dir.glob("*.parquet"))

    # --- SQLite operations ---

    def get_metadata(self, symbol: str) -> dict | None:
        """Get metadata for a symbol."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM market_data_meta WHERE symbol = ?", (symbol,)
            ).fetchone()
            if row is None:
                return None
            return {
                "symbol": row[0],
                "first_date": row[1],
                "last_date": row[2],
                "bar_count": row[3],
                "last_updated": row[4],
            }

    def save_trades(self, trades_df: pd.DataFrame) -> None:
        """Save trades to SQLite."""
        if trades_df.empty:
            return
        with self._get_conn() as conn:
            trades_df.to_sql("trades", conn, if_exists="append", index=False)

    def load_trades(self, strategy: str | None = None, source: str = "backtest") -> pd.DataFrame:
        """Load trades from SQLite."""
        query = "SELECT * FROM trades WHERE source = ?"
        params: list = [source]
        if strategy:
            query += " AND strategy = ?"
            params.append(strategy)
        with self._get_conn() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def save_snapshot(self, snapshot: dict) -> None:
        """Save a portfolio snapshot."""
        with self._get_conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO portfolio_snapshots
                   (snapshot_date, source, total_equity, open_positions_count,
                    total_heat_r, drawdown_from_peak_pct, peak_equity)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    snapshot["snapshot_date"],
                    snapshot["source"],
                    snapshot["total_equity"],
                    snapshot["open_positions_count"],
                    snapshot["total_heat_r"],
                    snapshot["drawdown_from_peak_pct"],
                    snapshot["peak_equity"],
                ),
            )

    def load_snapshots(self, source: str = "backtest") -> pd.DataFrame:
        """Load portfolio snapshots."""
        with self._get_conn() as conn:
            return pd.read_sql_query(
                "SELECT * FROM portfolio_snapshots WHERE source = ? ORDER BY snapshot_date",
                conn,
                params=[source],
            )
