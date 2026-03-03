"""Core immutable data models for the Serenity trading system."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from serenity.core.enums import Direction, ExitReason, OrderType, PositionStatus


@dataclass(frozen=True)
class Bar:
    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    adjusted_close: float


@dataclass(frozen=True)
class Signal:
    strategy: str
    symbol: str
    direction: Direction
    entry_price: float
    stop_price: float
    target_price: float | None
    timestamp: datetime
    strength: float
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Position:
    position_id: str
    strategy: str
    symbol: str
    direction: Direction
    entry_date: date
    entry_price: float
    shares: int
    stop_price: float
    target_price: float | None
    risk_amount: float
    status: PositionStatus
    current_stop: float | None = None
    metadata: dict = field(default_factory=dict, compare=False)


@dataclass(frozen=True)
class Trade:
    trade_id: str
    position: Position
    exit_date: date
    exit_price: float
    exit_reason: ExitReason
    pnl: float
    r_multiple: float
    holding_days: int


@dataclass(frozen=True)
class Order:
    order_id: str
    signal: Signal
    shares: int
    order_type: OrderType
    risk_amount: float
