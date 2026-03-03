"""Trading domain logic - strategies, risk, signals, universe.

This module contains the core business logic for trading:
- Strategy framework and implementations
- Risk management (position sizing, heat tracking, kill switches)
- Signal filtering and prioritization
- Universe building and filtering
"""

from serenity.domain.strategies.base import Strategy
from serenity.domain.strategies.registry import StrategyRegistry
from serenity.domain.risk.engine import RiskEngine, RiskDecision
from serenity.domain.risk.position_sizer import PositionSizer, SizingResult
from serenity.domain.risk.exposure import ExposureTracker, ExposureState
from serenity.domain.risk.kill_switch import KillSwitchMonitor, KillSwitchStatus
from serenity.domain.signals.filters import SignalPipeline
from serenity.domain.signals.models import MarketContext
from serenity.domain.universe.builder import UniverseBuilder, get_base_list, load_universe_config

__all__ = [
    # Strategies
    "Strategy",
    "StrategyRegistry",
    # Risk
    "RiskEngine",
    "RiskDecision",
    "PositionSizer",
    "SizingResult",
    "ExposureTracker",
    "ExposureState",
    "KillSwitchMonitor",
    "KillSwitchStatus",
    # Signals
    "SignalPipeline",
    "MarketContext",
    # Universe
    "UniverseBuilder",
    "get_base_list",
    "load_universe_config",
]
