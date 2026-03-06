"""Abstract base class for all Serenity strategies."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

from serenity.core.models import Signal

if TYPE_CHECKING:
    from serenity.domain.market.regime import MarketRegime


class Strategy(ABC):
    """Base class that all strategy implementations must inherit from.

    Each strategy is responsible for:
    - Declaring its name and required lookback period
    - Computing signals from OHLCV data for a given date
    """

    @abstractmethod
    def name(self) -> str:
        """Return the unique identifier for this strategy."""
        ...

    @abstractmethod
    def compute_signals(
        self, data: dict[str, pd.DataFrame], as_of_date: date
    ) -> list[Signal]:
        """Compute trading signals for all symbols as of the given date.

        Parameters
        ----------
        data:
            Mapping of symbol -> DataFrame with columns:
            date, open, high, low, close, volume, adjusted_close.
            Data is expected to contain at least ``required_lookback_days``
            rows prior to *as_of_date*.
        as_of_date:
            The date to evaluate signals for.  Only data on or before this
            date should be used (no look-ahead).

        Returns
        -------
        list[Signal]
            Zero or more Signal objects for symbols that meet entry criteria.
        """
        ...

    @property
    @abstractmethod
    def required_lookback_days(self) -> int:
        """Minimum calendar days of historical data required."""
        ...

    def set_regime(self, regime: "MarketRegime") -> None:
        """Receive current market regime before compute_signals is called.

        Override in strategies that use regime as an entry gate.
        Default is a no-op — regime is ignored unless overridden.
        """
        pass

    def use_4stage_regime(self) -> bool:
        """Whether this strategy requires 4-stage regime detection (SPY 50/200MA).

        When True, the engine passes short_ma_period=50 to detect_regime(),
        enabling WEAK_BULL classification alongside BULL/NEUTRAL/BEAR.
        Default is False — standard 3-stage detection.
        """
        return False
