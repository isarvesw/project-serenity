"""Market-level analysis: regime detection, macro filters.

Exports:
    MarketRegime   -- three-state enum (BULL / NEUTRAL / BEAR)
    detect_regime  -- classify current market regime from SPY data
"""

from .regime import MarketRegime, detect_regime

__all__ = ["MarketRegime", "detect_regime"]
