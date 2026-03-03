"""Automated trade logging and journaling."""

from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd

from serenity.core.models import Trade
from serenity.platform.data.storage import DataStore

logger = logging.getLogger(__name__)


class TradeJournal:
    """Records trades to SQLite for review and analysis."""

    def __init__(self, store: DataStore, source: str = "backtest"):
        self._store = store
        self._source = source
        self._trades: list[Trade] = []

    def record(self, trade: Trade) -> None:
        """Record a completed trade."""
        self._trades.append(trade)

    def flush(self) -> None:
        """Write all recorded trades to storage."""
        if not self._trades:
            return

        records = []
        for t in self._trades:
            records.append({
                "trade_id": t.trade_id,
                "strategy": t.position.strategy,
                "symbol": t.position.symbol,
                "direction": t.position.direction.value,
                "entry_date": t.position.entry_date.isoformat(),
                "entry_price": t.position.entry_price,
                "exit_date": t.exit_date.isoformat(),
                "exit_price": t.exit_price,
                "stop_price": t.position.stop_price,
                "target_price": t.position.target_price,
                "shares": t.position.shares,
                "risk_amount": t.position.risk_amount,
                "r_multiple": t.r_multiple,
                "pnl": t.pnl,
                "pnl_pct": (
                    t.pnl / (t.position.entry_price * t.position.shares) * 100
                    if t.position.shares > 0
                    else 0.0
                ),
                "exit_reason": t.exit_reason.value,
                "holding_days": t.holding_days,
                "source": self._source,
                "created_at": datetime.now().isoformat(),
            })

        df = pd.DataFrame(records)
        self._store.save_trades(df)
        logger.info(f"Flushed {len(records)} trades to journal")
        self._trades.clear()

    @property
    def trade_count(self) -> int:
        return len(self._trades)
