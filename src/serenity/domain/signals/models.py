"""Data models for market context and signal metadata."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class MarketContext:
    """Snapshot of broad market conditions used by signal filters.

    Attributes
    ----------
    date:
        The date this context applies to.
    vix_level:
        Current VIX close value, or None if unavailable.
    vix_percentile:
        VIX percentile rank over the lookback window (0-100), or None.
    market_trend:
        Overall market regime: ``"bullish"``, ``"bearish"``, or ``"neutral"``.
    spy_above_200ma:
        Whether SPY is trading above its 200-day moving average, or None
        if not computed.
    """

    date: date
    vix_level: float | None = None
    vix_percentile: float | None = None
    market_trend: str = "neutral"  # bullish, bearish, neutral
    spy_above_200ma: bool | None = None
