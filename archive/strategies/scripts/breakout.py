"""Breakout strategy -- trend continuation on new highs with volume."""
from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd
import pandas_ta as ta  # noqa: F401 -- used via DataFrame accessor

from serenity.config.models import StrategyConfig
from serenity.core.enums import Direction
from serenity.core.models import Signal
from serenity.strategies.base import Strategy

logger = logging.getLogger(__name__)

_STRATEGY_NAME = "breakout"


class Breakout(Strategy):
    """Breakout strategy: buy breakouts of recent highs with volume confirmation.

    Entry criteria (all must be true):
        1. Price breaks above N-day high (default 20-day)
        2. Volume > average volume * volume_multiple (default 1.5x)
        3. Price is above trend MA (default 50-period SMA) -- uptrend
        4. ADX > threshold (default 25) -- strong trend

    Stop:  Lower of (20-day low) or (entry_price - ATR * atr_multiple)
    Target: entry_price + (risk * primary_target_r)
    Trailing: After 2R profit, trail by 2 ATR below highest high

    Signal strength is normalized based on breakout magnitude and volume.
    """

    def __init__(self, config: StrategyConfig) -> None:
        self._config = config
        params = config.parameters

        # Lookback periods
        self._breakout_period: int = int(params.get("breakout_period", 20))
        self._trend_ma_period: int = int(params.get("trend_ma_period", 50))
        self._volume_period: int = int(params.get("volume_period", 20))
        self._atr_period: int = int(params.get("atr_period", 14))
        self._adx_period: int = int(params.get("adx_period", 14))

        # Thresholds
        self._volume_multiple: float = float(params.get("volume_multiple", 1.5))
        self._adx_threshold: float = float(params.get("adx_threshold", 25.0))

        # Stop / target
        self._atr_multiple: float = float(config.stop_rules.atr_multiple)
        self._primary_target_r: float = float(config.exit_rules.primary_target_r)

    # ------------------------------------------------------------------
    # Strategy interface
    # ------------------------------------------------------------------

    def name(self) -> str:
        return _STRATEGY_NAME

    @property
    def required_lookback_days(self) -> int:
        # Need enough bars for longest indicator plus padding
        return max(
            self._breakout_period,
            self._trend_ma_period,
            self._volume_period,
            self._atr_period,
            self._adx_period,
        ) + 20

    def compute_signals(
        self, data: dict[str, pd.DataFrame], as_of_date: date
    ) -> list[Signal]:
        """Scan all symbols and return signals for those meeting entry rules."""
        signals: list[Signal] = []

        for symbol, df in data.items():
            signal = self._evaluate_symbol(symbol, df, as_of_date)
            if signal is not None:
                signals.append(signal)

        return signals

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _evaluate_symbol(
        self, symbol: str, df: pd.DataFrame, as_of_date: date
    ) -> Signal | None:
        """Evaluate a single symbol and return a Signal or None."""
        df = self._prepare_dataframe(df, as_of_date)
        if df is None:
            return None

        df = self._compute_indicators(df)
        if df is None or len(df) < 2:
            return None

        current = df.iloc[-1]
        previous = df.iloc[-2]

        # --- Entry rule checks ---
        checks: dict[str, bool] = {}

        # 1. Breakout: current high exceeds N-day high
        checks["breakout"] = bool(current["high"] > current["highest_high"])

        # 2. Volume confirmation
        checks["volume"] = bool(current["volume"] > current["avg_volume"] * self._volume_multiple)

        # 3. Uptrend: price above trend MA
        checks["uptrend"] = bool(current["close"] > current["trend_ma"])

        # 4. Strong trend: ADX above threshold
        checks["strong_trend"] = bool(current["adx"] > self._adx_threshold)

        if not all(checks.values()):
            return None

        # --- Compute signal details ---
        entry_price = float(current["close"])
        atr_value = float(current["atr"])

        # Stop: lower of 20-day low or ATR-based stop
        atr_stop = entry_price - (atr_value * self._atr_multiple)
        swing_low = float(current["lowest_low"])
        stop_price = max(atr_stop, swing_low)  # Use closer stop

        risk = entry_price - stop_price
        target_price = entry_price + (risk * self._primary_target_r)

        # Strength: normalized score based on breakout magnitude and volume surge
        strength = self._compute_strength(current, previous)

        return Signal(
            strategy=self.name(),
            symbol=symbol,
            direction=Direction.LONG,
            entry_price=round(entry_price, 2),
            stop_price=round(stop_price, 2),
            target_price=round(target_price, 2),
            timestamp=datetime.combine(as_of_date, datetime.min.time()),
            strength=round(strength, 4),
            metadata={
                "breakout_high": round(float(current["highest_high"]), 2),
                "volume_ratio": round(float(current["volume"] / current["avg_volume"]), 2),
                "adx": round(float(current["adx"]), 2),
                "atr": round(atr_value, 4),
            },
        )

    def _prepare_dataframe(
        self, df: pd.DataFrame, as_of_date: date
    ) -> pd.DataFrame | None:
        """Prepare and filter DataFrame for analysis."""
        if df.empty:
            return None

        # Ensure date column is proper datetime type
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df["date"]):
            df["date"] = pd.to_datetime(df["date"])

        # Create date column for comparison (datetime.date objects)
        df["_date"] = df["date"].dt.date

        # Filter to data up to as_of_date
        df = df[df["_date"] <= as_of_date].copy()
        df = df.sort_values("date").reset_index(drop=True)

        # Need enough data for lookback
        if len(df) < self.required_lookback_days:
            return None

        return df

    def _compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame | None:
        """Compute technical indicators needed for signal generation."""
        try:
            # Trend MA (50-day SMA)
            df["trend_ma"] = df["close"].rolling(window=self._trend_ma_period).mean()

            # Breakout levels (20-day high/low)
            df["highest_high"] = df["high"].shift(1).rolling(window=self._breakout_period).max()
            df["lowest_low"] = df["low"].shift(1).rolling(window=self._breakout_period).min()

            # Volume indicators
            df["avg_volume"] = df["volume"].rolling(window=self._volume_period).mean()

            # ATR for stops
            df.ta.atr(length=self._atr_period, append=True)
            df.rename(columns={f"ATRr_{self._atr_period}": "atr"}, inplace=True)

            # ADX for trend strength
            df.ta.adx(length=self._adx_period, append=True)
            df.rename(columns={f"ADX_{self._adx_period}": "adx"}, inplace=True)

            # Drop rows with NaN in critical columns
            df.dropna(subset=["trend_ma", "highest_high", "avg_volume", "atr", "adx"], inplace=True)

            return df if not df.empty else None

        except Exception as e:
            logger.warning(f"Failed to compute indicators: {e}")
            return None

    def _compute_strength(self, current: pd.Series, previous: pd.Series) -> float:
        """Compute signal strength based on breakout quality."""
        # Factors:
        # 1. Breakout magnitude (how far above previous high)
        # 2. Volume surge (how much above average)
        # 3. ADX strength (how strong the trend)

        # Breakout magnitude (normalized 0-1, capped at 2 ATR)
        breakout_amount = current["high"] - current["highest_high"]
        breakout_score = min(breakout_amount / (current["atr"] * 2), 1.0)

        # Volume surge (normalized 0-1, capped at 3x average)
        volume_ratio = current["volume"] / current["avg_volume"]
        volume_score = min((volume_ratio - 1.0) / 2.0, 1.0)  # 1x-3x maps to 0-1

        # ADX strength (normalized 0-1, 25-50 range)
        adx_score = min((current["adx"] - 25) / 25, 1.0)

        # Weighted average: breakout 40%, volume 30%, ADX 30%
        strength = (0.4 * breakout_score) + (0.3 * volume_score) + (0.3 * adx_score)

        return max(0.0, min(strength, 1.0))  # Clamp to [0, 1]
