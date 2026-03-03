"""Market regime detection using SPY 200-day moving average.

Three-state regime filter:
  BULL:    SPY > 200MA AND 200MA slope > +threshold
  NEUTRAL: 200MA slope within +/-threshold (regardless of price vs MA)
  BEAR:    SPY < 200MA OR 200MA slope < -threshold

The regime gate is evaluated once per day and applies globally — it either
allows all signals (BULL) or blocks all signals (NEUTRAL / BEAR).
"""

from __future__ import annotations

from datetime import date
from enum import Enum

import pandas as pd


class MarketRegime(Enum):
    """Three-state market regime classification."""

    BULL = "bull"
    NEUTRAL = "neutral"
    BEAR = "bear"


def detect_regime(
    spy_df: pd.DataFrame,
    as_of_date: date,
    ma_period: int = 200,
    slope_period: int = 20,
    slope_threshold: float = 0.005,
) -> MarketRegime:
    """Detect market regime from SPY price data as of a given date.

    Algorithm:
        1. Compute SPY {ma_period}-day simple moving average.
        2. Compute slope = (MA_today - MA_{slope_period}_days_ago) / MA_{slope_period}_days_ago
        3. Apply three-state classification:
            - BULL:    SPY close > MA  AND  slope > +slope_threshold
            - NEUTRAL: |slope| <= slope_threshold  (flat trend, regardless of price position)
            - BEAR:    SPY close < MA  OR   slope < -slope_threshold

    Args:
        spy_df:          DataFrame with at least 'date' and 'close' columns (all dates).
        as_of_date:      Evaluation date. Only rows up to this date are used.
        ma_period:       Moving average period (default 200).
        slope_period:    Look-back in trading days for slope measurement (default 20).
        slope_threshold: Minimum fractional slope to qualify as trending (default 0.005 = 0.5%).

    Returns:
        MarketRegime enum value.  Returns NEUTRAL if there is insufficient data.
    """
    if spy_df is None or spy_df.empty:
        return MarketRegime.NEUTRAL

    # Work on a copy filtered to as_of_date
    df = spy_df[spy_df["date"] <= as_of_date].copy()

    # Need ma_period + slope_period rows to compute slope on the first MA value
    min_required = ma_period + slope_period
    if len(df) < min_required:
        return MarketRegime.NEUTRAL

    # Compute simple moving average
    df = df.sort_values("date").reset_index(drop=True)
    df["ma"] = df["close"].rolling(window=ma_period).mean()

    # Get values at as_of_date (last row after filtering)
    current = df.iloc[-1]
    ma_now = current["ma"]

    if pd.isna(ma_now):
        return MarketRegime.NEUTRAL

    # Get MA value slope_period trading days ago
    past_row = df.iloc[-(slope_period + 1)]
    ma_past = past_row["ma"]

    if pd.isna(ma_past) or ma_past == 0:
        return MarketRegime.NEUTRAL

    # Fractional slope: positive = rising, negative = falling
    slope = (ma_now - ma_past) / ma_past

    spy_close = current["close"]
    above_ma = spy_close > ma_now

    # Three-state classification
    if above_ma and slope > slope_threshold:
        return MarketRegime.BULL
    elif slope < -slope_threshold:
        return MarketRegime.BEAR
    elif not above_ma:
        # Price below MA is always at least BEAR (even if slope is flat)
        return MarketRegime.BEAR
    else:
        # Slope is flat (within threshold) and price is above MA
        return MarketRegime.NEUTRAL
