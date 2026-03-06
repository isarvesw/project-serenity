"""Market regime detection using SPY moving averages.

Three-state regime (default):
  BULL:      SPY > 200MA AND 200MA slope > +threshold
  NEUTRAL:   200MA slope within +/-threshold (regardless of price vs MA)
  BEAR:      SPY < 200MA OR 200MA slope < -threshold

Four-state regime (when short_ma_period provided to detect_regime):
  BULL:      SPY > 200MA AND 50MA > 200MA AND 200MA slope > +threshold
  WEAK_BULL: SPY > 200MA AND 50MA < 200MA (price holding above 200MA but trend deteriorating)
  NEUTRAL:   200MA slope within +/-threshold
  BEAR:      SPY < 200MA OR 200MA slope < -threshold

WEAK_BULL captures SPY corrections where price is still above the 200MA but the
50MA has crossed below — indicating a primary uptrend that is losing momentum.
"""

from __future__ import annotations

from datetime import date
from enum import Enum

import pandas as pd


class MarketRegime(Enum):
    """Market regime classification."""

    BULL = "bull"
    CHOPPY_BULL = "choppy_bull"  # SPY above 200MA but VIX elevated (50–75th pct)
    WEAK_BULL = "weak_bull"      # SPY above 200MA but 50MA < 200MA (4-stage, experimental)
    NEUTRAL = "neutral"
    BEAR = "bear"


def detect_regime(
    spy_df: pd.DataFrame,
    as_of_date: date,
    ma_period: int = 200,
    slope_period: int = 20,
    slope_threshold: float = 0.005,
    short_ma_period: int | None = None,
    vix_series: pd.Series | None = None,
    vix_percentile_threshold: float = 0.50,
    vix_lookback_days: int = 252,
) -> MarketRegime:
    """Detect market regime from SPY price data as of a given date.

    Algorithm (3-stage, default):
        1. Compute SPY {ma_period}-day simple moving average.
        2. Compute slope = (MA_today - MA_{slope_period}_days_ago) / MA_{slope_period}_days_ago
        3. Classify:
            - BULL:    SPY close > MA  AND  slope > +slope_threshold
            - NEUTRAL: |slope| <= slope_threshold
            - BEAR:    SPY close < MA  OR   slope < -slope_threshold

    Choppy-bull extension (when vix_series provided):
        After a BULL classification, check VIX percentile over trailing {vix_lookback_days} days.
        If VIX > {vix_percentile_threshold} percentile → CHOPPY_BULL instead of BULL.
        CHOPPY_BULL = market technically in uptrend but VIX elevated (chop, not panic).
        Typical threshold: 0.50 (above median VIX = elevated for a bull market).

    4-stage extension (when short_ma_period provided, experimental):
        After a BULL classification, additionally check:
            - If SPY {short_ma_period}MA < SPY {ma_period}MA → WEAK_BULL instead of BULL

    Args:
        spy_df:                  DataFrame with 'date' and 'close' columns.
        as_of_date:              Evaluation date — no look-ahead.
        ma_period:               Long MA period (default 200).
        slope_period:            Look-back for slope (default 20).
        slope_threshold:         Min fractional slope to qualify as trending (default 0.005).
        short_ma_period:         If provided, enables WEAK_BULL detection. Typical: 50.
        vix_series:              Optional pd.Series of daily VIX closes (date index).
                                 When provided, enables CHOPPY_BULL detection.
        vix_percentile_threshold: VIX percentile above which BULL → CHOPPY_BULL (default 0.50).
        vix_lookback_days:       Rolling window for VIX percentile (default 252 = 1yr).

    Returns:
        MarketRegime enum value. Returns NEUTRAL if there is insufficient data.
    """
    if spy_df is None or spy_df.empty:
        return MarketRegime.NEUTRAL

    # Work on a copy filtered to as_of_date
    df = spy_df[spy_df["date"] <= as_of_date].copy()

    # Need ma_period + slope_period rows to compute slope on the first MA value
    min_required = ma_period + slope_period
    if len(df) < min_required:
        return MarketRegime.NEUTRAL

    # Compute long moving average and slope
    df = df.sort_values("date").reset_index(drop=True)
    df["ma"] = df["close"].rolling(window=ma_period).mean()

    current = df.iloc[-1]
    ma_now = current["ma"]

    if pd.isna(ma_now):
        return MarketRegime.NEUTRAL

    past_row = df.iloc[-(slope_period + 1)]
    ma_past = past_row["ma"]

    if pd.isna(ma_past) or ma_past == 0:
        return MarketRegime.NEUTRAL

    slope = (ma_now - ma_past) / ma_past
    spy_close = current["close"]
    above_ma = spy_close > ma_now

    # Three-state classification
    if above_ma and slope > slope_threshold:
        base_regime = MarketRegime.BULL
    elif slope < -slope_threshold:
        base_regime = MarketRegime.BEAR
    elif not above_ma:
        base_regime = MarketRegime.BEAR
    else:
        base_regime = MarketRegime.NEUTRAL

    # Choppy-bull extension: downgrade BULL → CHOPPY_BULL when VIX is elevated
    if base_regime == MarketRegime.BULL and vix_series is not None:
        vix_as_of = vix_series[vix_series.index <= pd.Timestamp(as_of_date)]
        if len(vix_as_of) >= vix_lookback_days:
            window = vix_as_of.iloc[-vix_lookback_days:]
            current_vix = float(vix_as_of.iloc[-1])
            pct_rank = float((window < current_vix).sum()) / len(window)
            if pct_rank >= vix_percentile_threshold:
                return MarketRegime.CHOPPY_BULL

    # 4-stage extension: downgrade BULL → WEAK_BULL when short MA < long MA
    if base_regime == MarketRegime.BULL and short_ma_period is not None:
        if len(df) >= short_ma_period:
            short_ma_now = df["close"].iloc[-short_ma_period:].mean()
            if short_ma_now < ma_now:
                return MarketRegime.WEAK_BULL

    return base_regime
