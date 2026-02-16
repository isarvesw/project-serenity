"""Event types for the Serenity backtest engine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from serenity.core.models import Order, Signal


@dataclass(frozen=True)
class MarketEvent:
    date: date


@dataclass(frozen=True)
class SignalEvent:
    signal: Signal


@dataclass(frozen=True)
class OrderEvent:
    order: Order


@dataclass(frozen=True)
class FillEvent:
    order: Order
    fill_price: float
    fill_date: date
    slippage: float
