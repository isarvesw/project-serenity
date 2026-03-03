"""YFinance data provider implementation."""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from serenity.platform.data.providers.base import DataProvider

logger = logging.getLogger(__name__)


class YFinanceProvider(DataProvider):
    """Fetches daily OHLCV data from Yahoo Finance via yfinance."""

    def __init__(
        self,
        rate_limit_seconds: float = 1.0,
        max_retries: int = 3,
        timeout_seconds: int = 30,
    ):
        self._rate_limit = rate_limit_seconds
        self._max_retries = max_retries
        self._timeout = timeout_seconds
        self._last_request_time: float = 0.0

    @property
    def name(self) -> str:
        return "yfinance"

    def _rate_limit_wait(self) -> None:
        elapsed = time.monotonic() - self._last_request_time
        if elapsed < self._rate_limit:
            time.sleep(self._rate_limit - elapsed)
        self._last_request_time = time.monotonic()

    def fetch_daily_bars(
        self, symbol: str, start_date: date, end_date: date
    ) -> pd.DataFrame:
        self._rate_limit_wait()

        # yfinance end_date is exclusive, so add 1 day
        end_str = (end_date + timedelta(days=1)).isoformat()
        start_str = start_date.isoformat()

        for attempt in range(1, self._max_retries + 1):
            try:
                ticker = yf.Ticker(symbol)
                df = ticker.history(
                    start=start_str,
                    end=end_str,
                    auto_adjust=False,
                    timeout=self._timeout,
                )
                if df.empty:
                    logger.warning(f"No data returned for {symbol}")
                    return pd.DataFrame()

                return self._normalize(df, symbol)
            except Exception as e:
                logger.warning(f"Attempt {attempt}/{self._max_retries} failed for {symbol}: {e}")
                if attempt < self._max_retries:
                    time.sleep(self._rate_limit * attempt)

        logger.error(f"All {self._max_retries} attempts failed for {symbol}")
        return pd.DataFrame()

    def fetch_multiple(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> dict[str, pd.DataFrame]:
        results: dict[str, pd.DataFrame] = {}
        for symbol in symbols:
            df = self.fetch_daily_bars(symbol, start_date, end_date)
            if not df.empty:
                results[symbol] = df
        return results

    @staticmethod
    def _normalize(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """Normalize yfinance output to standard column format."""
        df = df.copy()
        df.index = pd.to_datetime(df.index).normalize()

        # Map columns
        col_map = {
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
            "Adj Close": "adjusted_close",
        }
        df = df.rename(columns=col_map)

        # Keep only needed columns
        keep = ["open", "high", "low", "close", "volume", "adjusted_close"]
        available = [c for c in keep if c in df.columns]
        df = df[available]

        # Add symbol and date columns
        df["symbol"] = symbol
        df["date"] = df.index.date
        df = df.reset_index(drop=True)

        # Reorder
        cols = ["symbol", "date", "open", "high", "low", "close", "volume", "adjusted_close"]
        return df[[c for c in cols if c in df.columns]]
