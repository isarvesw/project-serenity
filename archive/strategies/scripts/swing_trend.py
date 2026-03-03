"""SwingTrend strategy -- trend-following swing entries on pullbacks."""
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

_STRATEGY_NAME = "swing_trend"


class SwingTrend(Strategy):
    """Swing-trend strategy: buy pullbacks in confirmed uptrends.

    Entry criteria (all must be true):
        1. Price is above the trend MA (default 50-period SMA) -- uptrend.
        2. Price has pulled back to the entry MA zone (default 20-period SMA).
        3. RSI is in the defined range (default 40-50) -- not overbought.
        4. Bullish reversal candle is present (engulfing-like pattern).

    Stop:  entry_price - (ATR * atr_multiple)
    Target: entry_price + (risk * primary_target_r)

    Signal strength is a normalised confluence score in [0, 1].
    """

    def __init__(self, config: StrategyConfig) -> None:
        self._config = config
        params = config.parameters

        # Indicator periods
        self._trend_ma_period: int = int(params.get("trend_ma_period", 50))
        self._entry_ma_period: int = int(params.get("entry_ma_period", 20))
        self._rsi_period: int = int(params.get("rsi_period", 14))
        self._atr_period: int = int(params.get("atr_period", 14))

        # RSI acceptable range
        rsi_range = params.get("rsi_range", [40, 50])
        self._rsi_lower: float = float(rsi_range[0])
        self._rsi_upper: float = float(rsi_range[1])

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
        # Need enough bars for the longest indicator plus some padding.
        return max(
            self._trend_ma_period,
            self._entry_ma_period,
            self._rsi_period,
            self._atr_period,
        ) + 20  # extra padding for indicator warm-up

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

        # 1. Uptrend: price above trend MA
        checks["above_trend_ma"] = bool(current["close"] > current["trend_ma"])

        # 2. Pullback to entry MA zone (within 2% of entry MA)
        entry_ma = current["entry_ma"]
        pullback_tolerance = entry_ma * 0.02
        checks["pullback_to_ma"] = bool(
            current["low"] <= entry_ma + pullback_tolerance
        )

        # 3. RSI in acceptable range
        rsi_val = current["rsi"]
        checks["rsi_in_range"] = bool(
            self._rsi_lower <= rsi_val <= self._rsi_upper
        )

        # 4. Bullish reversal candle
        checks["bullish_reversal"] = self._is_bullish_reversal(current, previous)

        if not all(checks.values()):
            return None

        # --- Compute signal details ---
        entry_price = float(current["close"])
        atr_value = float(current["atr"])
        risk = atr_value * self._atr_multiple
        stop_price = entry_price - risk
        target_price = entry_price + (risk * self._primary_target_r)

        # Strength: normalised confluence score (all 4 checks passed = 1.0,
        # but we weight by how strongly each condition is met).
        strength = self._compute_strength(current, previous, entry_ma)

        return Signal(
            strategy=_STRATEGY_NAME,
            symbol=symbol,
            direction=Direction.LONG,
            entry_price=entry_price,
            stop_price=round(stop_price, 2),
            target_price=round(target_price, 2),
            timestamp=datetime.combine(as_of_date, datetime.min.time()),
            strength=round(strength, 4),
            metadata={
                "trend_ma": round(float(current["trend_ma"]), 2),
                "entry_ma": round(float(current["entry_ma"]), 2),
                "rsi": round(float(current["rsi"]), 2),
                "atr": round(atr_value, 4),
            },
        )

    def _prepare_dataframe(
        self, df: pd.DataFrame, as_of_date: date
    ) -> pd.DataFrame | None:
        """Filter to rows on or before as_of_date and validate length."""
        df = df.copy()

        # Ensure date column is a proper date type for comparison.
        if not pd.api.types.is_datetime64_any_dtype(df["date"]):
            df["date"] = pd.to_datetime(df["date"])
        df["_date"] = df["date"].dt.date

        df = df.loc[df["_date"] <= as_of_date].copy()
        df = df.sort_values("date").reset_index(drop=True)

        min_rows = self.required_lookback_days
        if len(df) < min_rows:
            logger.debug(
                "Insufficient data for %s: have %d rows, need %d",
                "symbol",
                len(df),
                min_rows,
            )
            return None

        return df

    def _compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame | None:
        """Attach technical indicators to the dataframe."""
        try:
            df["trend_ma"] = ta.sma(df["close"], length=self._trend_ma_period)
            df["entry_ma"] = ta.sma(df["close"], length=self._entry_ma_period)
            df["rsi"] = ta.rsi(df["close"], length=self._rsi_period)
            df["atr"] = ta.atr(
                df["high"], df["low"], df["close"], length=self._atr_period
            )
        except Exception:
            logger.exception("Indicator computation failed")
            return None

        # Drop rows where indicators are still warming up (NaN).
        df = df.dropna(subset=["trend_ma", "entry_ma", "rsi", "atr"])
        if len(df) < 2:
            return None

        return df

    @staticmethod
    def _is_bullish_reversal(current: pd.Series, previous: pd.Series) -> bool:
        """Detect a bullish reversal (engulfing-like) pattern.

        Conditions:
        1. Current candle is green (close > open).
        2. Previous candle is red (close < open).
        3. Current close > previous high (engulfing-like).
        """
        current_green = current["close"] > current["open"]
        previous_red = previous["close"] < previous["open"]
        engulfing = current["close"] > previous["high"]
        return bool(current_green and previous_red and engulfing)

    def _compute_strength(
        self,
        current: pd.Series,
        previous: pd.Series,
        entry_ma: float,
    ) -> float:
        """Compute a confluence-based signal strength in [0, 1].

        Sub-scores:
        - Trend strength: how far above trend MA (capped contribution).
        - RSI positioning: how centred RSI is within the target range.
        - Engulfing quality: relative size of the bullish candle body.
        """
        scores: list[float] = []

        # Trend strength: distance above trend MA as fraction of price.
        trend_ma = float(current["trend_ma"])
        price = float(current["close"])
        trend_pct = (price - trend_ma) / trend_ma if trend_ma > 0 else 0.0
        trend_score = min(trend_pct / 0.10, 1.0)  # cap at 10% above MA
        scores.append(max(trend_score, 0.0))

        # RSI positioning: ideal is middle of range.
        rsi = float(current["rsi"])
        rsi_mid = (self._rsi_lower + self._rsi_upper) / 2.0
        rsi_half_range = (self._rsi_upper - self._rsi_lower) / 2.0
        rsi_score = 1.0 - abs(rsi - rsi_mid) / rsi_half_range if rsi_half_range > 0 else 0.5
        scores.append(max(rsi_score, 0.0))

        # Engulfing quality: current body size relative to previous range.
        current_body = abs(float(current["close"]) - float(current["open"]))
        prev_range = abs(float(previous["high"]) - float(previous["low"]))
        engulf_score = min(current_body / prev_range, 1.0) if prev_range > 0 else 0.5
        scores.append(engulf_score)

        # Average all sub-scores.
        return sum(scores) / len(scores) if scores else 0.0
