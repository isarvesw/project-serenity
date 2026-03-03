"""Performance metrics calculator for backtest results."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from serenity.core.models import Trade


@dataclass
class PerformanceMetrics:
    """Comprehensive performance metrics from a backtest run."""

    # Trade statistics
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0

    # PnL
    total_pnl: float = 0.0
    avg_pnl: float = 0.0
    avg_winner: float = 0.0
    avg_loser: float = 0.0
    largest_winner: float = 0.0
    largest_loser: float = 0.0

    # R-multiples
    expectancy_r: float = 0.0
    avg_r_multiple: float = 0.0
    profit_factor: float = 0.0

    # Drawdown
    max_drawdown_pct: float = 0.0
    max_drawdown_duration_days: int = 0

    # Returns
    total_return_pct: float = 0.0
    annualized_return_pct: float = 0.0
    sharpe_ratio: float = 0.0

    # Holding
    avg_holding_days: float = 0.0
    min_holding_days: int = 0
    max_holding_days: int = 0

    # Holding period breakdown (% of trades by duration bucket)
    pct_day_trades: float = 0.0       # 0–1 days — compliance flag
    pct_swing_trades: float = 0.0     # 2–29 days
    pct_positional_trades: float = 0.0  # 30–89 days
    pct_trend_trades: float = 0.0     # 90+ days

    # Equity
    final_equity: float = 0.0
    peak_equity: float = 0.0

    # Strategy breakdown
    strategy_metrics: dict[str, dict] = field(default_factory=dict)


class MetricsCalculator:
    """Calculates performance metrics from trades and equity curve."""

    def __init__(self, initial_equity: float, risk_free_rate: float = 0.05):
        self._initial_equity = initial_equity
        self._risk_free_rate = risk_free_rate

    def calculate(
        self,
        trades: list[Trade],
        equity_curve: pd.DataFrame,
    ) -> PerformanceMetrics:
        """Calculate all performance metrics.

        Args:
            trades: List of completed trades.
            equity_curve: DataFrame with columns 'date' and 'equity'.
        """
        metrics = PerformanceMetrics()

        if not trades:
            metrics.final_equity = self._initial_equity
            metrics.peak_equity = self._initial_equity
            return metrics

        # Trade statistics
        metrics.total_trades = len(trades)
        pnls = [t.pnl for t in trades]
        r_multiples = [t.r_multiple for t in trades]
        holding_days = [t.holding_days for t in trades]

        winners = [p for p in pnls if p > 0]
        losers = [p for p in pnls if p <= 0]

        metrics.winning_trades = len(winners)
        metrics.losing_trades = len(losers)
        metrics.win_rate = len(winners) / len(trades) if trades else 0.0

        # PnL stats
        metrics.total_pnl = sum(pnls)
        metrics.avg_pnl = np.mean(pnls)
        metrics.avg_winner = np.mean(winners) if winners else 0.0
        metrics.avg_loser = np.mean(losers) if losers else 0.0
        metrics.largest_winner = max(pnls) if pnls else 0.0
        metrics.largest_loser = min(pnls) if pnls else 0.0

        # R-multiples
        metrics.avg_r_multiple = np.mean(r_multiples)
        metrics.expectancy_r = metrics.avg_r_multiple

        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(p for p in pnls if p < 0))
        metrics.profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        # Holding period
        metrics.avg_holding_days = np.mean(holding_days) if holding_days else 0.0
        metrics.min_holding_days = min(holding_days) if holding_days else 0
        metrics.max_holding_days = max(holding_days) if holding_days else 0

        # Holding period breakdown
        n = len(holding_days)
        if n:
            metrics.pct_day_trades = sum(1 for d in holding_days if d <= 1) / n * 100
            metrics.pct_swing_trades = sum(1 for d in holding_days if 2 <= d <= 29) / n * 100
            metrics.pct_positional_trades = sum(1 for d in holding_days if 30 <= d <= 89) / n * 100
            metrics.pct_trend_trades = sum(1 for d in holding_days if d >= 90) / n * 100

        # Equity curve metrics
        if not equity_curve.empty and "equity" in equity_curve.columns:
            equities = equity_curve["equity"].values
            metrics.final_equity = float(equities[-1])
            metrics.peak_equity = float(np.max(equities))

            # Total return
            metrics.total_return_pct = (
                (metrics.final_equity - self._initial_equity) / self._initial_equity * 100
            )

            # Annualized return
            if "date" in equity_curve.columns and len(equity_curve) > 1:
                dates = pd.to_datetime(equity_curve["date"])
                years = (dates.iloc[-1] - dates.iloc[0]).days / 365.25
                if years > 0:
                    total_return = metrics.final_equity / self._initial_equity
                    metrics.annualized_return_pct = (
                        (total_return ** (1 / years) - 1) * 100
                    )

            # Drawdown
            peak = np.maximum.accumulate(equities)
            drawdowns = (peak - equities) / peak
            metrics.max_drawdown_pct = float(np.max(drawdowns)) * 100

            # Max drawdown duration
            in_drawdown = drawdowns > 0
            if in_drawdown.any():
                dd_groups = np.diff(np.where(np.concatenate(([False], in_drawdown, [False])))[0])
                if len(dd_groups) > 0:
                    metrics.max_drawdown_duration_days = int(np.max(dd_groups))

            # Sharpe ratio (daily returns)
            if len(equities) > 1:
                daily_returns = np.diff(equities) / equities[:-1]
                if np.std(daily_returns) > 0:
                    excess_daily = np.mean(daily_returns) - self._risk_free_rate / 252
                    metrics.sharpe_ratio = (
                        excess_daily / np.std(daily_returns) * np.sqrt(252)
                    )

        # Strategy breakdown
        strategies = set(t.position.strategy for t in trades)
        for strat in strategies:
            strat_trades = [t for t in trades if t.position.strategy == strat]
            strat_pnls = [t.pnl for t in strat_trades]
            strat_r = [t.r_multiple for t in strat_trades]
            strat_winners = [p for p in strat_pnls if p > 0]

            strat_gross_profit = sum(p for p in strat_pnls if p > 0)
            strat_gross_loss = abs(sum(p for p in strat_pnls if p < 0))

            metrics.strategy_metrics[strat] = {
                "trade_count": len(strat_trades),
                "win_rate": len(strat_winners) / len(strat_trades) if strat_trades else 0.0,
                "expectancy_r": float(np.mean(strat_r)),
                "profit_factor": (
                    strat_gross_profit / strat_gross_loss if strat_gross_loss > 0 else float("inf")
                ),
                "total_pnl": sum(strat_pnls),
            }

        return metrics
