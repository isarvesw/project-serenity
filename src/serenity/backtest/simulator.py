"""Fill simulation with slippage modeling for backtesting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from serenity.config.models import SlippageConfig, CommissionsConfig
from serenity.core.enums import Direction
from serenity.core.models import Order


@dataclass(frozen=True)
class FillResult:
    """Result of simulating a fill."""

    order: Order
    fill_price: float
    fill_date: date
    slippage: float
    commission: float
    filled: bool
    rejection_reason: str = ""


class FillSimulator:
    """Simulates order fills using next-bar-open + slippage."""

    def __init__(
        self,
        slippage_config: SlippageConfig,
        commissions_config: CommissionsConfig,
    ):
        self._slippage = slippage_config
        self._commissions = commissions_config

    def simulate_fill(
        self,
        order: Order,
        next_bar: pd.Series,
        fill_date: date,
    ) -> FillResult:
        """Simulate filling an order at the next bar's open + slippage.

        Args:
            order: The order to fill.
            next_bar: The next day's bar data (must have 'open', 'high', 'low').
            fill_date: The date of the fill.
        """
        open_price = float(next_bar["open"])
        high_price = float(next_bar["high"])
        low_price = float(next_bar["low"])

        # Calculate slippage
        slippage = self._calculate_slippage(order)

        # Apply slippage based on direction
        if order.signal.direction == Direction.LONG:
            fill_price = open_price + slippage
            # Check if price was achievable
            if fill_price > high_price:
                return FillResult(
                    order=order,
                    fill_price=0.0,
                    fill_date=fill_date,
                    slippage=slippage,
                    commission=0.0,
                    filled=False,
                    rejection_reason="Fill price exceeds high of day",
                )
        else:
            fill_price = open_price - slippage
            if fill_price < low_price:
                return FillResult(
                    order=order,
                    fill_price=0.0,
                    fill_date=fill_date,
                    slippage=slippage,
                    commission=0.0,
                    filled=False,
                    rejection_reason="Fill price below low of day",
                )

        commission = self._calculate_commission(order.shares, fill_price)

        return FillResult(
            order=order,
            fill_price=round(fill_price, 4),
            fill_date=fill_date,
            slippage=slippage,
            commission=commission,
            filled=True,
        )

    def _calculate_slippage(self, order: Order) -> float:
        if self._slippage.model == "fixed":
            return self._slippage.fixed_per_share
        return 0.0

    def _calculate_commission(self, shares: int, price: float) -> float:
        if self._commissions.model == "zero":
            return 0.0
        return 0.0
