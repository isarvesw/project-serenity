"""Execution environments - backtest, paper, live.

This module contains different execution environments:
- Backtest engine (historical simulation)
- Fill simulator (realistic order fills)
- Walk-forward testing framework
- (Future: Paper trading, live trading, brokers)
"""

from serenity.execution.backtest.engine import BacktestEngine, BacktestResult, PortfolioState
from serenity.execution.backtest.simulator import FillSimulator, FillResult
from serenity.execution.backtest.metrics import MetricsCalculator, PerformanceMetrics
from serenity.execution.backtest.walk_forward import (
    WalkForwardTester,
    WalkForwardResult,
    WalkForwardWindow,
)

__all__ = [
    # Backtest
    "BacktestEngine",
    "BacktestResult",
    "PortfolioState",
    # Simulator
    "FillSimulator",
    "FillResult",
    # Metrics
    "MetricsCalculator",
    "PerformanceMetrics",
    # Walk-forward
    "WalkForwardTester",
    "WalkForwardResult",
    "WalkForwardWindow",
]
