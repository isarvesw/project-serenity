"""Tests for performance report formatting."""

import pytest
import pandas as pd
from datetime import date

from serenity.analytics.reports import format_metrics_report
from serenity.execution.backtest.engine import BacktestResult
from serenity.execution.backtest.metrics import PerformanceMetrics
from serenity.core.models import Trade, Position
from serenity.core.enums import Direction, PositionStatus, ExitReason


def create_sample_result(
    total_trades: int = 10,
    win_rate: float = 0.6,
    total_pnl: float = 5000.0,
    max_dd_pct: float = -15.0,
    sharpe: float = 1.5,
    include_strategy_breakdown: bool = False,
) -> BacktestResult:
    """Create sample BacktestResult for testing."""
    # Create metrics
    metrics = PerformanceMetrics(
        total_trades=total_trades,
        winning_trades=int(total_trades * win_rate),
        losing_trades=total_trades - int(total_trades * win_rate),
        win_rate=win_rate,
        total_pnl=total_pnl,
        avg_winner=1000.0,
        avg_loser=-500.0,
        largest_winner=2000.0,
        largest_loser=-800.0,
        expectancy_r=0.5,
        profit_factor=2.0,
        max_drawdown_pct=max_dd_pct,
        total_return_pct=5.0,
        annualized_return_pct=6.5,
        sharpe_ratio=sharpe,
        avg_holding_days=5.5,
        max_holding_days=15,
        peak_equity=105000.0,
    )

    if include_strategy_breakdown:
        metrics.strategy_metrics = {
            "SwingTrend": {
                "trade_count": 6,
                "win_rate": 0.67,
                "expectancy_r": 0.6,
                "profit_factor": 2.5,
                "total_pnl": 3000.0,
            },
            "MeanReversion": {
                "trade_count": 4,
                "win_rate": 0.50,
                "expectancy_r": 0.4,
                "profit_factor": 1.5,
                "total_pnl": 2000.0,
            },
        }

    # Create equity curve
    equity_curve = pd.DataFrame({
        "date": pd.date_range(start="2023-01-01", periods=10, freq="D"),
        "equity": [100000, 100500, 101000, 101500, 102000, 102500, 103000, 103500, 104000, 105000],
    })

    # Create result
    result = BacktestResult(
        trades=[],
        equity_curve=equity_curve,
        metrics=metrics,
        initial_equity=100000.0,
        final_equity=105000.0,
    )

    return result


# ============================================================================
# Basic Formatting Tests
# ============================================================================


class TestBasicFormatting:
    """Test basic report formatting."""

    def test_format_basic_report(self):
        """format_metrics_report generates basic report."""
        result = create_sample_result()

        report = format_metrics_report(result)

        # Should contain key sections
        assert "SERENITY BACKTEST REPORT" in report
        assert "Portfolio Summary" in report
        assert "Trade Statistics" in report
        assert "PnL" in report

    def test_format_includes_equity_values(self):
        """Report includes initial and final equity."""
        result = create_sample_result()

        report = format_metrics_report(result)

        assert "Initial Equity:" in report
        assert "100,000.00" in report
        assert "Final Equity:" in report
        assert "105,000.00" in report

    def test_format_includes_returns(self):
        """Report includes return metrics."""
        result = create_sample_result()

        report = format_metrics_report(result)

        assert "Total Return:" in report
        assert "Annualized Return:" in report
        assert "Sharpe Ratio:" in report

    def test_format_includes_trade_metrics(self):
        """Report includes trade statistics."""
        result = create_sample_result(
            total_trades=25,
            win_rate=0.64,
        )

        report = format_metrics_report(result)

        assert "Total Trades:" in report
        assert "25" in report
        assert "Win Rate:" in report
        assert "64.0%" in report

    def test_format_includes_pnl_metrics(self):
        """Report includes P&L metrics."""
        result = create_sample_result(
            total_pnl=8500.0,
        )
        result.metrics.total_pnl = 8500.0

        report = format_metrics_report(result)

        assert "Total PnL:" in report
        assert "8,500.00" in report

    def test_format_includes_drawdown(self):
        """Report includes max drawdown."""
        result = create_sample_result(max_dd_pct=-18.0)

        report = format_metrics_report(result)

        assert "Max Drawdown:" in report
        assert "-18.00%" in report

    def test_format_includes_holding_period(self):
        """Report includes holding period stats."""
        result = create_sample_result()
        result.metrics.avg_holding_days = 6.5
        result.metrics.max_holding_days = 20

        report = format_metrics_report(result)

        assert "Avg Holding Days:" in report
        assert "6.5" in report
        assert "Max Holding Days:" in report
        assert "20" in report


# ============================================================================
# Strategy Breakdown Tests
# ============================================================================


class TestStrategyBreakdown:
    """Test strategy breakdown formatting."""

    def test_format_with_strategy_breakdown(self):
        """Report includes strategy breakdown when present."""
        result = create_sample_result(include_strategy_breakdown=True)

        report = format_metrics_report(result)

        assert "Strategy Breakdown" in report
        assert "SwingTrend" in report
        assert "MeanReversion" in report

    def test_format_strategy_metrics(self):
        """Strategy breakdown shows per-strategy metrics."""
        result = create_sample_result(include_strategy_breakdown=True)

        report = format_metrics_report(result)

        # Check SwingTrend metrics
        assert "SwingTrend:" in report
        assert "Trades: 6" in report
        assert "67.0%" in report  # Win rate
        assert "0.6000R" in report  # Expectancy
        assert "3,000.00" in report  # PnL

    def test_format_without_strategy_breakdown(self):
        """Report omits breakdown section when not present."""
        result = create_sample_result(include_strategy_breakdown=False)

        report = format_metrics_report(result)

        assert "Strategy Breakdown" not in report


# ============================================================================
# Edge Cases Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and special values."""

    def test_format_zero_trades(self):
        """Report handles zero trades gracefully."""
        result = create_sample_result(total_trades=0, win_rate=0.0)

        report = format_metrics_report(result)

        assert "Total Trades:" in report
        assert "0" in report

    def test_format_perfect_win_rate(self):
        """Report handles 100% win rate."""
        result = create_sample_result(win_rate=1.0)

        report = format_metrics_report(result)

        assert "Win Rate:" in report
        assert "100.0%" in report

    def test_format_zero_win_rate(self):
        """Report handles 0% win rate."""
        result = create_sample_result(win_rate=0.0)

        report = format_metrics_report(result)

        assert "Win Rate:" in report
        assert "0.0%" in report

    def test_format_negative_pnl(self):
        """Report handles negative total P&L."""
        result = create_sample_result(total_pnl=-5000.0)

        report = format_metrics_report(result)

        assert "Total PnL:" in report
        assert "-5,000.00" in report

    def test_format_large_drawdown(self):
        """Report handles large drawdowns."""
        result = create_sample_result(max_dd_pct=-45.0)

        report = format_metrics_report(result)

        assert "Max Drawdown:" in report
        assert "-45.00%" in report

    def test_format_negative_sharpe(self):
        """Report handles negative Sharpe ratio."""
        result = create_sample_result(sharpe=-0.5)

        report = format_metrics_report(result)

        assert "Sharpe Ratio:" in report
        assert "-0.50" in report

    def test_format_single_trade(self):
        """Report handles single trade scenario."""
        result = create_sample_result(total_trades=1, win_rate=1.0)

        report = format_metrics_report(result)

        assert "Total Trades:" in report
        assert "1" in report

    def test_format_very_large_numbers(self):
        """Report handles large capital values."""
        result = create_sample_result()
        result.initial_equity = 1000000.0
        result.final_equity = 1250000.0
        result.metrics.total_pnl = 250000.0

        report = format_metrics_report(result)

        assert "1,000,000.00" in report
        assert "1,250,000.00" in report
        assert "250,000.00" in report

    def test_format_is_string(self):
        """format_metrics_report returns a string."""
        result = create_sample_result()

        report = format_metrics_report(result)

        assert isinstance(report, str)
        assert len(report) > 0

    def test_format_multiline_output(self):
        """Report contains multiple lines."""
        result = create_sample_result()

        report = format_metrics_report(result)

        lines = report.split("\n")
        assert len(lines) > 20  # Should have many lines

    def test_format_contains_separators(self):
        """Report has separator lines."""
        result = create_sample_result()

        report = format_metrics_report(result)

        # Should have separator lines
        assert "=" * 60 in report

    def test_format_all_sections_present(self):
        """Report has all expected sections."""
        result = create_sample_result()

        report = format_metrics_report(result)

        assert "Portfolio Summary" in report
        assert "Trade Statistics" in report
        assert "PnL" in report
        assert "R-Multiples" in report
        assert "Holding Period" in report
