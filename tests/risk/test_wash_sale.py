"""Tests for WashSaleTracker."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from serenity.domain.risk.wash_sale import WashSaleTracker, WASH_SALE_WINDOW_DAYS


def _make_trade(symbol: str, pnl: float, exit_date: date):
    trade = MagicMock()
    trade.pnl = pnl
    trade.exit_date = exit_date
    trade.position.symbol = symbol
    return trade


class TestWashSaleTracker:
    def test_no_prior_exit_returns_false(self):
        tracker = WashSaleTracker()
        is_ws, msg = tracker.check("AAPL", date(2024, 1, 15))
        assert not is_ws
        assert msg == ""

    def test_profit_exit_not_recorded(self):
        tracker = WashSaleTracker()
        tracker.on_trade_closed(_make_trade("AAPL", pnl=100.0, exit_date=date(2024, 1, 1)))
        is_ws, _ = tracker.check("AAPL", date(2024, 1, 10))
        assert not is_ws

    def test_loss_exit_within_window_triggers_warning(self):
        tracker = WashSaleTracker()
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-50.0, exit_date=date(2024, 1, 1)))
        is_ws, msg = tracker.check("AAPL", date(2024, 1, 15))
        assert is_ws
        assert "WASH SALE" in msg
        assert "AAPL" in msg

    def test_loss_exit_same_day_triggers_warning(self):
        tracker = WashSaleTracker()
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-10.0, exit_date=date(2024, 1, 1)))
        is_ws, _ = tracker.check("AAPL", date(2024, 1, 1))
        assert is_ws

    def test_loss_exit_on_boundary_day_triggers_warning(self):
        tracker = WashSaleTracker()
        exit_date = date(2024, 1, 1)
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-10.0, exit_date=exit_date))
        is_ws, _ = tracker.check("AAPL", date(2024, 1, 31))  # exactly 30 days
        assert is_ws

    def test_loss_exit_after_window_no_warning(self):
        tracker = WashSaleTracker()
        exit_date = date(2024, 1, 1)
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-10.0, exit_date=exit_date))
        is_ws, _ = tracker.check("AAPL", date(2024, 2, 1))  # 31 days
        assert not is_ws

    def test_different_symbols_independent(self):
        tracker = WashSaleTracker()
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-50.0, exit_date=date(2024, 1, 1)))
        is_ws, _ = tracker.check("MSFT", date(2024, 1, 10))
        assert not is_ws

    def test_most_recent_loss_exit_used(self):
        tracker = WashSaleTracker()
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-50.0, exit_date=date(2024, 1, 1)))
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-20.0, exit_date=date(2024, 2, 1)))
        # 31 days from first exit, but only 10 days from second
        is_ws, _ = tracker.check("AAPL", date(2024, 2, 11))
        assert is_ws

    def test_recent_loss_exit_accessor(self):
        tracker = WashSaleTracker()
        assert tracker.recent_loss_exit("AAPL") is None
        tracker.on_trade_closed(_make_trade("AAPL", pnl=-10.0, exit_date=date(2024, 1, 1)))
        assert tracker.recent_loss_exit("AAPL") == date(2024, 1, 1)
