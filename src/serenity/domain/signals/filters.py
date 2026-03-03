"""Signal filters -- post-processing pipeline for raw strategy signals."""
from __future__ import annotations

import logging
from collections.abc import Callable

from serenity.core.enums import Direction
from serenity.core.models import Signal
from serenity.domain.signals.models import MarketContext

logger = logging.getLogger(__name__)

# A filter function takes a Signal and MarketContext and returns True to keep.
FilterFunc = Callable[[Signal, MarketContext], bool]


class SignalPipeline:
    """Apply an ordered sequence of filter functions to a list of signals.

    Filters are applied in registration order.  A signal must pass **all**
    filters to survive the pipeline.  Rejected signals are logged at DEBUG
    level.
    """

    def __init__(self, filters: list[FilterFunc] | None = None) -> None:
        self._filters: list[FilterFunc] = list(filters) if filters else []

    def add_filter(self, func: FilterFunc) -> None:
        """Append a filter function to the pipeline."""
        self._filters.append(func)

    def apply(
        self, signals: list[Signal], context: MarketContext
    ) -> list[Signal]:
        """Run all filters over *signals* and return those that pass."""
        surviving: list[Signal] = []
        for signal in signals:
            if self._passes_all(signal, context):
                surviving.append(signal)
        logger.info(
            "SignalPipeline: %d/%d signals passed filters",
            len(surviving),
            len(signals),
        )
        return surviving

    def _passes_all(self, signal: Signal, context: MarketContext) -> bool:
        for f in self._filters:
            if not f(signal, context):
                logger.debug(
                    "Signal %s/%s rejected by filter %s",
                    signal.symbol,
                    signal.strategy,
                    f.__name__,
                )
                return False
        return True


# -----------------------------------------------------------------------
# Built-in filter functions
# -----------------------------------------------------------------------


def regime_filter(signal: Signal, context: MarketContext) -> bool:
    """Filter signals based on market regime.

    Rules:
    - LONG signals are blocked when market_trend is ``"bearish"``.
    - SHORT signals are blocked when market_trend is ``"bullish"``.
    - Neutral regime allows all directions.
    """
    if signal.direction == Direction.LONG and context.market_trend == "bearish":
        return False
    if signal.direction == Direction.SHORT and context.market_trend == "bullish":
        return False
    return True


def volatility_filter(signal: Signal, context: MarketContext) -> bool:
    """Filter signals based on VIX level.

    Rules:
    - If VIX level is above 30, block all new signals (extreme fear regime).
    - If VIX percentile is above 80, block LONG signals (elevated volatility
      environment unfavourable for swing longs).
    - Otherwise, allow the signal.

    If VIX data is unavailable (None), the filter passes by default so that
    missing data does not silently block all trading.
    """
    if context.vix_level is not None and context.vix_level > 30:
        return False

    if context.vix_percentile is not None and context.vix_percentile > 80:
        if signal.direction == Direction.LONG:
            return False

    return True
