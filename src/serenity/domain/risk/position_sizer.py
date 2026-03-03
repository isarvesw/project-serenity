"""R-based position sizing for the Serenity trading system.

Every trade risks exactly 1R (a defined percentage of equity).
Position size is derived from that risk budget and the distance to the stop.

See: thesis/04_RISK_MANAGEMENT.md
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class SizingResult:
    """Result of a position sizing calculation."""

    shares: int
    risk_amount: float
    risk_per_share: float


class PositionSizer:
    """Calculates position size based on fixed-fractional R-risk.

    shares = floor(equity * r_percent / risk_per_share)

    Constraints enforced:
    - At least 1 share if the risk budget allows it.
    - Total position cost (shares * entry_price) must not exceed equity.
    - Entry and stop prices must be valid (positive, non-equal).
    """

    def calculate(
        self,
        equity: float,
        r_percent: float,
        entry_price: float,
        stop_price: float,
    ) -> SizingResult:
        """Calculate position size based on R-risk.

        Args:
            equity: Current account equity.
            r_percent: Risk per trade as a decimal fraction (e.g. 0.01 = 1%).
            entry_price: Planned entry price.
            stop_price: Initial stop-loss price.

        Returns:
            SizingResult with computed shares, dollar risk, and per-share risk.

        Raises:
            ValueError: If inputs are invalid (non-positive prices, equal
                entry/stop, non-positive equity or r_percent).
        """
        if equity <= 0:
            raise ValueError(f"Equity must be positive, got {equity}")
        if r_percent <= 0:
            raise ValueError(f"r_percent must be positive, got {r_percent}")
        if entry_price <= 0:
            raise ValueError(f"entry_price must be positive, got {entry_price}")
        if stop_price <= 0:
            raise ValueError(f"stop_price must be positive, got {stop_price}")

        risk_per_share = abs(entry_price - stop_price)
        if risk_per_share == 0:
            raise ValueError("entry_price and stop_price must differ")

        risk_amount = equity * r_percent
        raw_shares = risk_amount / risk_per_share
        shares = int(math.floor(raw_shares))

        # Ensure total position cost does not exceed equity.
        if shares > 0:
            max_affordable = int(math.floor(equity / entry_price))
            shares = min(shares, max_affordable)

        # Guarantee at least 1 share if the risk budget covers per-share risk
        # and the trader can afford at least one share.
        if shares == 0 and risk_amount >= risk_per_share and entry_price <= equity:
            shares = 1

        # Actual risk amount based on final share count.
        actual_risk = shares * risk_per_share

        return SizingResult(
            shares=shares,
            risk_amount=actual_risk,
            risk_per_share=risk_per_share,
        )
