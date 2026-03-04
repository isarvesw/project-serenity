"""Wash sale tracking for the Serenity trading system.

Wash sale rule (US tax): a tax loss is disallowed if the same security (or
substantially identical security) is repurchased within 30 days before or after
the sale that generated the loss.

This is a tax accounting rule, NOT a trading rule. We track wash sale events for
accounting accuracy and warn when they occur, but we do NOT block trades.

Design decision D-037: track-only, non-blocking. Configurable via
`track_wash_sales` flag in backtest config.

See: docs/ai-chats/deep-dives/09-was-sales.md
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from serenity.core.models import Trade

logger = logging.getLogger(__name__)

WASH_SALE_WINDOW_DAYS = 30  # Calendar days


class WashSaleTracker:
    """Tracks potential wash sale events.

    Records the most recent loss exit date per symbol. When a new entry signal
    arrives for a symbol that had a loss exit within the last 30 days, logs a
    WARNING. Trading is not blocked — accounting is the concern, not strategy.
    """

    def __init__(self) -> None:
        # symbol → most recent loss exit date
        self._loss_exits: dict[str, date] = {}

    def on_trade_closed(self, trade: Trade) -> None:
        """Record a loss exit for wash sale tracking.

        Args:
            trade: The completed trade. Only loss trades are recorded.
        """
        if trade.pnl < 0:
            self._loss_exits[trade.position.symbol] = trade.exit_date

    def check(self, symbol: str, as_of_date: date) -> tuple[bool, str]:
        """Check if entering this symbol would trigger a wash sale warning.

        Args:
            symbol: Ticker symbol being considered for entry.
            as_of_date: Date of the potential new entry.

        Returns:
            (is_wash_sale, warning_message). is_wash_sale is True if a loss
            exit for this symbol occurred within the 30-day window. The warning
            message is empty if no wash sale applies.
        """
        exit_date = self._loss_exits.get(symbol)
        if exit_date is None:
            return False, ""

        days_since = (as_of_date - exit_date).days
        if 0 <= days_since <= WASH_SALE_WINDOW_DAYS:
            days_remaining = WASH_SALE_WINDOW_DAYS - days_since
            msg = (
                f"WASH SALE: re-entering {symbol} {days_since}d after loss exit on {exit_date} "
                f"({days_remaining}d remaining in 30-day window) — "
                f"tax loss deferred, cost basis adjusted"
            )
            return True, msg

        return False, ""

    def recent_loss_exit(self, symbol: str) -> date | None:
        """Return the most recent loss exit date for a symbol, or None."""
        return self._loss_exits.get(symbol)
