"""Abstract base class for data providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd


class DataProvider(ABC):
    """Abstract interface for fetching market data from external sources."""

    @abstractmethod
    def fetch_daily_bars(
        self, symbol: str, start_date: date, end_date: date
    ) -> pd.DataFrame:
        """Fetch daily OHLCV bars for a symbol.

        Returns DataFrame with columns: date, open, high, low, close, volume, adjusted_close.
        Index is DatetimeIndex or date column. Sorted ascending by date.
        """
        ...

    @abstractmethod
    def fetch_multiple(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> dict[str, pd.DataFrame]:
        """Fetch daily bars for multiple symbols. Returns {symbol: DataFrame}."""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name identifier."""
        ...
