"""Mean Reversion strategy -- oversold bounces in established uptrends."""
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

_STRATEGY_NAME = "mean_reversion"


class MeanReversion(Strategy):
    """Mean Reversion strategy: buy oversold dips in long-term uptrends.

    Entry criteria (all must be true):
        1. RSI(14) < 30 -- oversold
        2. Price < lower Bollinger Band (20-period, 2 std dev) -- extended dip
        3. Price > 200-day MA -- long-term uptrend (avoid catching falling knives)

    Stop:  entry_price - (ATR * atr_multiple) (tighter than trend strategies)
    Target: entry_price + (risk * primary_target_r)  default 1.5R
    Trailing: trail to breakeven after 0.5R profit

    Signal strength is normalized based on RSI depth, BB penetration, and trend buffer.
    """

    def __init__(self, config: StrategyConfig) -> None:
        self._config = config
        params = config.parameters

        # Lookback periods
        self._rsi_period: int = int(params.get("rsi_period", 14))
        self._bb_period: int = int(params.get("bb_period", 20))
        self._bb_std: float = float(params.get("bb_std", 2.0))
        self._trend_ma_period: int = int(params.get("trend_ma_period", 200))
        self._atr_period: int = int(params.get("atr_period", 14))

        # Thresholds
        self._rsi_oversold: float = float(params.get("rsi_oversold", 30.0))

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
        # 200-day MA is the longest indicator; add padding
        return max(
            self._rsi_period,
            self._bb_period,
            self._trend_ma_period,
            self._atr_period,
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

        # 1. RSI oversold
        checks["rsi_oversold"] = bool(current["rsi"] < self._rsi_oversold)

        # 2. Price below lower Bollinger Band
        checks["below_bb_lower"] = bool(current["close"] < current["bb_lower"])

        # 3. Long-term uptrend: price above 200-day MA
        checks["uptrend"] = bool(current["close"] > current["trend_ma"])

        if not all(checks.values()):
            return None

        # --- Compute signal details ---
        entry_price = float(current["close"])
        atr_value = float(current["atr"])

        stop_price = entry_price - (atr_value * self._atr_multiple)
        risk = entry_price - stop_price
        target_price = entry_price + (risk * self._primary_target_r)

        strength = self._compute_strength(current)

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
                "rsi": round(float(current["rsi"]), 2),
                "bb_lower": round(float(current["bb_lower"]), 2),
                "bb_mid": round(float(current["bb_mid"]), 2),
                "trend_ma": round(float(current["trend_ma"]), 2),
                "atr": round(atr_value, 4),
            },
        )

    def _prepare_dataframe(
        self, df: pd.DataFrame, as_of_date: date
    ) -> pd.DataFrame | None:
        """Prepare and filter DataFrame for analysis."""
        if df.empty:
            return None

        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df["date"]):
            df["date"] = pd.to_datetime(df["date"])

        df["_date"] = df["date"].dt.date
        df = df[df["_date"] <= as_of_date].copy()
        df = df.sort_values("date").reset_index(drop=True)

        if len(df) < self.required_lookback_days:
            return None

        return df

    def _compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame | None:
        """Compute technical indicators needed for signal generation."""
        try:
            # Long-term trend MA (200-day)
            df["trend_ma"] = df["close"].rolling(window=self._trend_ma_period).mean()

            # RSI
            df.ta.rsi(length=self._rsi_period, append=True)
            df.rename(columns={f"RSI_{self._rsi_period}": "rsi"}, inplace=True)

            # Bollinger Bands
            # pandas_ta column format: BBL_{period}_{std}_{std} (std appears twice)
            df.ta.bbands(length=self._bb_period, std=self._bb_std, append=True)
            bb_suffix = f"{self._bb_period}_{self._bb_std}_{self._bb_std}"
            df.rename(
                columns={
                    f"BBL_{bb_suffix}": "bb_lower",
                    f"BBM_{bb_suffix}": "bb_mid",
                    f"BBU_{bb_suffix}": "bb_upper",
                },
                inplace=True,
            )

            # ATR for stops
            df.ta.atr(length=self._atr_period, append=True)
            df.rename(columns={f"ATRr_{self._atr_period}": "atr"}, inplace=True)

            # Drop rows with NaN in critical columns
            df.dropna(
                subset=["trend_ma", "rsi", "bb_lower", "atr"],
                inplace=True,
            )

            return df if not df.empty else None

        except Exception as e:
            logger.warning(f"Failed to compute indicators: {e}")
            return None

    def _compute_strength(self, current: pd.Series) -> float:
        """Compute signal strength based on oversold depth."""
        # Factors:
        # 1. RSI depth -- how far below 30 (deeper = stronger signal)
        # 2. BB penetration -- how far below lower band (relative to ATR)
        # 3. Trend buffer -- how far above 200MA (more buffer = safer)

        # RSI depth: 0→30 maps to 0→1 (30=0, 0=1)
        rsi_score = min((self._rsi_oversold - current["rsi"]) / self._rsi_oversold, 1.0)
        rsi_score = max(rsi_score, 0.0)

        # BB penetration: how many ATRs below lower band
        bb_penetration = (current["bb_lower"] - current["close"]) / current["atr"]
        bb_score = min(bb_penetration / 2.0, 1.0)  # 2 ATR below = max score
        bb_score = max(bb_score, 0.0)

        # Trend buffer: how far above 200MA as % of price
        trend_buffer = (current["close"] - current["trend_ma"]) / current["close"]
        trend_score = min(trend_buffer / 0.10, 1.0)  # 10% above = max score
        trend_score = max(trend_score, 0.0)

        # Weighted: RSI 40%, BB 40%, trend 20%
        strength = (0.4 * rsi_score) + (0.4 * bb_score) + (0.2 * trend_score)

        return max(0.0, min(strength, 1.0))
