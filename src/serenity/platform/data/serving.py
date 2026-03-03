"""Unified data query API — the only data interface other modules should use."""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from serenity.platform.data.cleaning import DataCleaner
from serenity.platform.data.providers.base import DataProvider
from serenity.platform.data.storage import DataStore

logger = logging.getLogger(__name__)


class DataService:
    """Unified data access layer. All modules query data through this."""

    def __init__(
        self,
        provider: DataProvider,
        store: DataStore,
        cleaner: DataCleaner | None = None,
    ):
        self._provider = provider
        self._store = store
        self._cleaner = cleaner or DataCleaner()

    def get_bars(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> pd.DataFrame:
        """Get clean OHLCV bars for a symbol. Reads from local store."""
        df = self._store.read_bars(symbol)
        if df.empty:
            return df

        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"]).dt.date
            if start_date:
                df = df[df["date"] >= start_date]
            if end_date:
                df = df[df["date"] <= end_date]

        return df.reset_index(drop=True)

    def get_multi_bars(
        self,
        symbols: list[str],
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, pd.DataFrame]:
        """Get bars for multiple symbols."""
        return {
            symbol: self.get_bars(symbol, start_date, end_date)
            for symbol in symbols
            if self._store.has_symbol(symbol)
        }

    def ingest(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> bool:
        """Fetch, clean, and store data for a symbol. Returns True on success."""
        logger.info(f"Ingesting {symbol} from {start_date} to {end_date}")

        df = self._provider.fetch_daily_bars(symbol, start_date, end_date)
        if df.empty:
            logger.warning(f"No data fetched for {symbol}")
            return False

        df, report = self._cleaner.validate_and_clean(df, symbol)
        if df.empty:
            logger.warning(f"All data cleaned out for {symbol}: {report.issues}")
            return False

        self._store.write_bars(symbol, df)
        logger.info(
            f"Ingested {symbol}: {report.rows_after} bars "
            f"({report.rows_before - report.rows_after} removed)"
        )
        return True

    def ingest_multiple(
        self,
        symbols: list[str],
        start_date: date,
        end_date: date,
    ) -> dict[str, bool]:
        """Ingest data for multiple symbols. Returns {symbol: success}."""
        results: dict[str, bool] = {}
        for symbol in symbols:
            results[symbol] = self.ingest(symbol, start_date, end_date)
        return results

    def available_symbols(self) -> list[str]:
        """List all symbols with local data."""
        return self._store.list_symbols()

    def get_metadata(self, symbol: str) -> dict | None:
        """Get metadata for a symbol's stored data."""
        return self._store.get_metadata(symbol)
