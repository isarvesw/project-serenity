"""Pullback strategy - trend continuation on mean-reversion entries.

This strategy enters on temporary pullbacks within established trends:
- Waits for strong trending stocks to pull back to support
- Enters when momentum resumes (break of prior day high)
- Supports both minimal (price action) and enhanced (indicator-based) variants
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import pandas as pd
import pandas_ta as ta

from serenity.config.models import StrategyConfig
from serenity.core.enums import Direction
from serenity.core.models import Signal
from serenity.domain import Strategy
from serenity.domain.market import MarketRegime, detect_regime
from serenity.domain.universe.sectors import load_sector_map


class PullbackStrategy(Strategy):
    """Pullback strategy with configurable minimal/enhanced variants.

    Supports:
    - Two pullback detection methods: consecutive down days OR % from high
    - Optional ADX filter (trending vs chopping)
    - Optional RSI filter (pullback strength)
    - Two stop methods: structure-based (pullback low) OR ATR-based
    - Configurable entry trigger: prior day high break OR reversal candle
    """

    def __init__(self, config: StrategyConfig, spy_data: pd.DataFrame | None = None):
        """Initialize the pullback strategy.

        Args:
            config:   Strategy configuration containing all parameters.
            spy_data: SPY OHLCV DataFrame used by the regime filter.
                      Pass None to disable the filter (graceful fallback).
        """
        self._config = config
        self._params = config.parameters
        self._sector_map = load_sector_map()
        self._spy_data = spy_data

        # Validate required parameters
        self._validate_parameters()

    def _validate_parameters(self) -> None:
        """Validate that required parameters are present in config."""
        required = [
            "ma_period",
            "min_down_days",
            "max_down_days",
            "min_pullback_pct",
            "max_pullback_pct",
        ]
        missing = [p for p in required if p not in self._params]
        if missing:
            raise ValueError(f"Missing required parameters: {missing}")

    def name(self) -> str:
        """Return strategy name from config."""
        return self._config.name

    @property
    def required_lookback_days(self) -> int:
        """Calculate required lookback period.

        Needs enough data for:
        - MA calculation (ma_period)
        - MA slope calculation (ma_slope_min_periods)
        - ATR calculation (atr_period if using ATR stops)
        - Pullback detection (20-day high)

        Returns calendar days with 1.5x buffer for safety.
        """
        ma_period = self._params.get("ma_period", 100)
        slope_periods = self._params.get("ma_slope_min_periods", 20)
        atr_period = self._params.get("atr_period", 14)

        # Need max of all lookbacks, plus buffer for slope calculation
        max_lookback = max(ma_period, 20, atr_period) + slope_periods

        # Convert trading days to calendar days (assume ~1.5x for weekends/holidays)
        return int(max_lookback * 1.5)

    def compute_signals(
        self, data: dict[str, pd.DataFrame], as_of_date: date
    ) -> list[Signal]:
        """Compute pullback signals for all symbols.

        Args:
            data: Symbol -> OHLCV DataFrame mapping
            as_of_date: Date to evaluate signals for

        Returns:
            List of Signal objects for symbols meeting entry criteria
        """
        # --- Regime gate (global, blocks all signals for non-bull regimes) ---
        use_regime_filter = self._params.get("use_regime_filter", True)
        if use_regime_filter and self._spy_data is not None:
            regime = detect_regime(
                self._spy_data,
                as_of_date,
                ma_period=self._params.get("regime_ma_period", 200),
                slope_period=self._params.get("regime_slope_period", 20),
                slope_threshold=self._params.get("regime_slope_threshold", 0.005),
            )
            if regime != MarketRegime.BULL:
                return []  # Sit out neutral and bear regimes
        # --- End regime gate ---

        signals = []

        for symbol, df in data.items():
            # Filter data up to as_of_date
            # Note: date column is datetime.date, as_of_date is also datetime.date
            df = df[df["date"] <= as_of_date].copy()

            if len(df) < self.required_lookback_days:
                continue  # Not enough data

            # Check if setup conditions are met
            if not self._check_trend_filter(df):
                continue

            # Check pullback conditions
            pullback_info = self._detect_pullback(df)
            if not pullback_info["is_pullback"]:
                continue

            # Check optional filters (ADX, RSI)
            if not self._check_optional_filters(df):
                continue

            # Check entry trigger
            if not self._check_entry_trigger(df, pullback_info):
                continue

            # Generate signal
            signal = self._create_signal(symbol, df, as_of_date, pullback_info)
            if signal:
                signals.append(signal)

        return signals

    def _check_trend_filter(self, df: pd.DataFrame) -> bool:
        """Check if stock is in an uptrend.

        Minimal version:
            - Price > MA
            - MA sloping upward

        Enhanced version (if use_dual_ma enabled):
            - Price > short MA
            - Short MA > long MA
        """
        # Calculate primary MA
        ma_period = self._params["ma_period"]
        ma_series = ta.sma(df["close"], length=ma_period)

        if ma_series is None or len(ma_series) == 0:
            return False  # Can't calculate MA

        df["ma"] = ma_series
        current = df.iloc[-1]

        # Check price above MA
        if pd.isna(current["ma"]) or current["close"] <= current["ma"]:
            return False

        # Check MA slope (rising over ma_slope_min_periods)
        slope_periods = self._params.get("ma_slope_min_periods", 20)
        if len(df) >= ma_period + slope_periods:
            ma_current = current["ma"]
            ma_past = df.iloc[-slope_periods]["ma"]
            if pd.isna(ma_past) or ma_current <= ma_past:
                return False

        # Enhanced: Dual MA check
        if self._params.get("use_dual_ma", False):
            ma_long_period = self._params.get("ma_long_period", 100)
            ma_long_series = ta.sma(df["close"], length=ma_long_period)

            if ma_long_series is None or len(ma_long_series) == 0:
                return False

            df["ma_long"] = ma_long_series

            # Re-fetch current row after adding ma_long column
            current_ma_long = df.iloc[-1]["ma_long"]

            if pd.isna(current_ma_long) or current["ma"] <= current_ma_long:
                return False

        return True

    def _detect_pullback(self, df: pd.DataFrame) -> dict:
        """Detect if current bar represents a pullback.

        Two methods (OR'ed):
        1. Consecutive down days (min_down_days to max_down_days)
        2. Pullback from 20-day high (min_pullback_pct to max_pullback_pct)

        Returns:
            Dict with:
                - is_pullback: bool
                - pullback_low: float (for structure-based stops)
                - method: str ("down_days" or "pct_from_high")
        """
        min_down_days = self._params["min_down_days"]
        max_down_days = self._params["max_down_days"]
        min_pullback_pct = self._params["min_pullback_pct"]
        max_pullback_pct = self._params["max_pullback_pct"]

        current = df.iloc[-1]

        # Method 1: Consecutive down days
        consecutive_down = 0
        for i in range(len(df) - 1, 0, -1):
            if df.iloc[i]["close"] < df.iloc[i - 1]["close"]:
                consecutive_down += 1
            else:
                break

        down_days_met = min_down_days <= consecutive_down <= max_down_days

        # Method 2: Pullback from 20-day high
        high_20d = df["high"].tail(20).max()
        pullback_pct = (high_20d - current["close"]) / high_20d
        pct_pullback_met = min_pullback_pct <= pullback_pct <= max_pullback_pct

        # Find pullback low (for stop placement)
        # Use the lowest low in the pullback period
        pullback_low = df["low"].tail(max(consecutive_down, 5)).min()

        return {
            "is_pullback": down_days_met or pct_pullback_met,
            "pullback_low": pullback_low,
            "method": "down_days" if down_days_met else "pct_from_high",
            "consecutive_down": consecutive_down,
            "pullback_pct": pullback_pct,
        }

    def _check_optional_filters(self, df: pd.DataFrame) -> bool:
        """Check optional ADX and RSI filters if enabled.

        ADX filter: Ensures stock is trending (not chopping)
        RSI filter: Ensures pullback is healthy (not oversold)
        """
        current = df.iloc[-1]

        # ADX filter (trending vs chopping)
        if self._params.get("use_adx_filter", False):
            adx_min = self._params.get("adx_min", 20)
            adx_period = self._params.get("adx_period", 14)

            adx_df = ta.adx(df["high"], df["low"], df["close"], length=adx_period)
            if adx_df is not None and f"ADX_{adx_period}" in adx_df.columns:
                current_adx = adx_df[f"ADX_{adx_period}"].iloc[-1]
                if current_adx < adx_min:
                    return False

        # RSI filter (pullback strength)
        if self._params.get("use_rsi_filter", False):
            rsi_min = self._params.get("rsi_min", 40)
            rsi_max = self._params.get("rsi_max", 50)
            rsi_period = self._params.get("rsi_period", 14)

            rsi = ta.rsi(df["close"], length=rsi_period)
            if rsi is not None:
                current_rsi = rsi.iloc[-1]
                if not (rsi_min <= current_rsi <= rsi_max):
                    return False

        return True

    def _check_entry_trigger(self, df: pd.DataFrame, pullback_info: dict) -> bool:
        """Check if entry trigger is met.

        Options:
        - prior_day_high: Current close > prior day high (momentum)
        - reversal_candle: Bullish reversal candle pattern (TODO: implement)
        """
        entry_trigger = self._params.get("entry_trigger", "prior_day_high")

        current = df.iloc[-1]
        prior = df.iloc[-2] if len(df) >= 2 else None

        if entry_trigger == "prior_day_high":
            if prior is None:
                return False
            return current["close"] > prior["high"]

        elif entry_trigger == "reversal_candle":
            # TODO: Implement bullish reversal candle detection
            # For now, fall back to prior day high
            if prior is None:
                return False
            return current["close"] > prior["high"]

        return False

    def _create_signal(
        self,
        symbol: str,
        df: pd.DataFrame,
        as_of_date: date,
        pullback_info: dict,
    ) -> Optional[Signal]:
        """Create a Signal object with calculated stop and target prices.

        Args:
            symbol: Stock symbol
            df: OHLCV data
            as_of_date: Signal date
            pullback_info: Pullback detection results

        Returns:
            Signal object or None if calculation fails
        """
        current = df.iloc[-1]
        entry_price = current["close"]

        # Calculate stop price
        stop_price = self._calculate_stop_price(df, entry_price, pullback_info)
        if stop_price is None or stop_price >= entry_price:
            return None  # Invalid stop

        # Calculate target price
        target_price = self._calculate_target_price(entry_price, stop_price)

        # Calculate signal strength (0-1 scale)
        # Based on pullback depth and trend strength
        strength = self._calculate_signal_strength(df, pullback_info)

        return Signal(
            strategy=self.name(),
            symbol=symbol,
            direction=Direction.LONG,
            entry_price=entry_price,
            stop_price=stop_price,
            target_price=target_price,
            timestamp=datetime.combine(as_of_date, datetime.min.time()),
            strength=strength,
            metadata={
                "sector": self._sector_map.get(symbol, "UNKNOWN"),
                "pullback_method": pullback_info["method"],
                "consecutive_down": pullback_info["consecutive_down"],
                "pullback_pct": pullback_info["pullback_pct"],
            },
        )

    def _calculate_stop_price(
        self, df: pd.DataFrame, entry_price: float, pullback_info: dict
    ) -> Optional[float]:
        """Calculate stop loss price.

        Methods:
        - pullback_low: Below pullback low with small buffer
        - atr_based: Entry - (ATR × multiplier)
        """
        stop_method = self._config.stop_rules.method

        if stop_method == "pullback_low":
            # Structure-based stop below pullback low
            pullback_low = pullback_info["pullback_low"]
            buffer_mult = self._params.get("buffer_atr_multiple", 0.2)

            # Calculate ATR for buffer
            atr_period = self._params.get("atr_period", 14)
            atr = ta.atr(df["high"], df["low"], df["close"], length=atr_period)
            if atr is None or len(atr) == 0:
                return None

            current_atr = atr.iloc[-1]
            stop_price = pullback_low - (current_atr * buffer_mult)

        elif stop_method == "atr_based":
            # ATR-based stop
            atr_period = self._params.get("atr_period", 14)
            atr_multiple = self._params.get("atr_multiple", 1.2)

            atr = ta.atr(df["high"], df["low"], df["close"], length=atr_period)
            if atr is None or len(atr) == 0:
                return None

            current_atr = atr.iloc[-1]
            stop_price = entry_price - (current_atr * atr_multiple)

        else:
            raise ValueError(f"Unknown stop method: {stop_method}")

        return stop_price

    def _calculate_target_price(
        self, entry_price: float, stop_price: float
    ) -> Optional[float]:
        """Calculate target price based on R-multiple.

        Target = Entry + (Risk × target_r)
        where Risk = Entry - Stop
        """
        target_r = self._config.exit_rules.primary_target_r
        risk_per_share = entry_price - stop_price
        target_price = entry_price + (risk_per_share * target_r)

        return target_price

    def _calculate_signal_strength(
        self, df: pd.DataFrame, pullback_info: dict
    ) -> float:
        """Calculate signal strength score (0.0 to 1.0).

        Factors:
        - Pullback depth (deeper = stronger)
        - Trend strength (steeper MA slope = stronger)
        - Volume confirmation (optional)

        Returns:
            Strength score between 0.0 and 1.0
        """
        # Base strength from pullback depth
        pullback_pct = pullback_info["pullback_pct"]
        min_pct = self._params["min_pullback_pct"]
        max_pct = self._params["max_pullback_pct"]

        # Normalize pullback depth (0.5 to 1.0)
        # Deeper pullbacks get higher scores
        depth_score = 0.5 + 0.5 * (
            (pullback_pct - min_pct) / (max_pct - min_pct)
        )
        depth_score = max(0.5, min(1.0, depth_score))

        # TODO: Add trend strength factor (MA slope)
        # TODO: Add volume confirmation factor

        return round(depth_score, 2)
