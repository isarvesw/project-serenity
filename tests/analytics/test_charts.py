"""Tests for chart generation - equity curve, drawdown, R-distribution."""

import pytest
from pathlib import Path
import tempfile
import shutil
from datetime import date
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for testing
import matplotlib.pyplot as plt

from serenity.analytics.charts import (
    plot_equity_curve,
    plot_drawdown,
    plot_r_distribution,
    plot_backtest_results,
)
from serenity.execution.backtest.engine import BacktestResult, PerformanceMetrics
from serenity.core.models import Trade, Position
from serenity.core.enums import Direction, ExitReason, PositionStatus


def create_sample_equity_curve() -> pd.DataFrame:
    """Create sample equity curve for testing."""
    dates = pd.date_range(start="2023-01-01", periods=10, freq="D")
    equity = [10000, 10100, 10050, 10200, 10150, 10300, 10250, 10400, 10500, 10600]
    cash = [8000, 8100, 8050, 8200, 8150, 8300, 8250, 8400, 8500, 8600]
    positions = [1, 1, 1, 1, 1, 1, 1, 1, 1, 0]

    return pd.DataFrame({
        "date": dates,
        "equity": equity,
        "cash": cash,
        "positions": positions,
    })


def create_sample_trades() -> list[Trade]:
    """Create sample trades for testing."""
    # Create positions first
    pos1 = Position(
        position_id="pos1",
        strategy="test_strategy",
        symbol="TEST1",
        direction=Direction.LONG,
        entry_date=date(2023, 1, 3),
        entry_price=100.0,
        shares=100,
        stop_price=95.0,
        target_price=110.0,
        risk_amount=500.0,
        status=PositionStatus.CLOSED,
    )

    pos2 = Position(
        position_id="pos2",
        strategy="test_strategy",
        symbol="TEST2",
        direction=Direction.LONG,
        entry_date=date(2023, 1, 6),
        entry_price=50.0,
        shares=200,
        stop_price=48.0,
        target_price=55.0,
        risk_amount=400.0,
        status=PositionStatus.CLOSED,
    )

    # Create trades with positions
    return [
        Trade(
            trade_id="trade1",
            position=pos1,
            exit_date=date(2023, 1, 5),
            exit_price=108.0,
            exit_reason=ExitReason.TARGET_HIT,
            pnl=800.0,
            r_multiple=1.6,
            holding_days=2,
        ),
        Trade(
            trade_id="trade2",
            position=pos2,
            exit_date=date(2023, 1, 8),
            exit_price=49.0,
            exit_reason=ExitReason.STOP_HIT,
            pnl=-200.0,
            r_multiple=-0.5,
            holding_days=2,
        ),
    ]


def create_sample_metrics() -> PerformanceMetrics:
    """Create sample performance metrics."""
    return PerformanceMetrics(
        total_trades=2,
        winning_trades=1,
        losing_trades=1,
        win_rate=0.5,
        total_pnl=600.0,
        avg_pnl=300.0,
        avg_winner=800.0,
        avg_loser=-200.0,
        largest_winner=800.0,
        largest_loser=-200.0,
        expectancy_r=0.55,
        avg_r_multiple=0.55,
        profit_factor=4.0,
        max_drawdown_pct=2.5,
        max_drawdown_duration_days=3,
        total_return_pct=6.0,
        annualized_return_pct=15.0,
        sharpe_ratio=1.5,
        avg_holding_days=2.0,
        max_holding_days=3,
        final_equity=10600.0,
        peak_equity=10600.0,
        strategy_metrics={},
    )


def create_sample_backtest_result() -> BacktestResult:
    """Create sample BacktestResult for testing."""
    return BacktestResult(
        trades=create_sample_trades(),
        equity_curve=create_sample_equity_curve(),
        metrics=create_sample_metrics(),
        initial_equity=10000.0,
        final_equity=10600.0,
    )


@pytest.fixture
def temp_chart_dir():
    """Create temporary directory for chart outputs."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    # Cleanup
    shutil.rmtree(temp_dir)


# ============================================================================
# Equity Curve Tests
# ============================================================================


class TestEquityCurve:
    """Test equity curve chart generation."""

    def test_equity_curve_creates_file(self, temp_chart_dir):
        """Equity curve plot creates PNG file."""
        result = create_sample_backtest_result()
        output_path = temp_chart_dir / "equity.png"

        plot_equity_curve(result, output_path, show=False)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_equity_curve_with_empty_data(self, temp_chart_dir, capsys):
        """Equity curve handles empty equity curve gracefully."""
        result = BacktestResult(
            trades=[],
            equity_curve=pd.DataFrame(),
            metrics=create_sample_metrics(),
            initial_equity=10000.0,
            final_equity=10000.0,
        )
        output_path = temp_chart_dir / "equity.png"

        plot_equity_curve(result, output_path, show=False)

        # Should print message and not create file
        captured = capsys.readouterr()
        assert "No equity curve data" in captured.out

    def test_equity_curve_closes_figure(self, temp_chart_dir):
        """Equity curve doesn't leave figures open."""
        result = create_sample_backtest_result()
        output_path = temp_chart_dir / "equity.png"

        # Get initial figure count
        initial_figs = len(plt.get_fignums())

        plot_equity_curve(result, output_path, show=False)

        # Figure count should be same (figure was closed)
        assert len(plt.get_fignums()) == initial_figs


# ============================================================================
# Drawdown Tests
# ============================================================================


class TestDrawdown:
    """Test drawdown chart generation."""

    def test_drawdown_creates_file(self, temp_chart_dir):
        """Drawdown plot creates PNG file."""
        result = create_sample_backtest_result()
        output_path = temp_chart_dir / "drawdown.png"

        plot_drawdown(result, output_path, show=False)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_drawdown_with_empty_data(self, temp_chart_dir, capsys):
        """Drawdown handles empty equity curve gracefully."""
        result = BacktestResult(
            trades=[],
            equity_curve=pd.DataFrame(),
            metrics=create_sample_metrics(),
            initial_equity=10000.0,
            final_equity=10000.0,
        )
        output_path = temp_chart_dir / "drawdown.png"

        plot_drawdown(result, output_path, show=False)

        # Should print message
        captured = capsys.readouterr()
        assert "No equity curve data" in captured.out

    def test_drawdown_closes_figure(self, temp_chart_dir):
        """Drawdown doesn't leave figures open."""
        result = create_sample_backtest_result()
        output_path = temp_chart_dir / "drawdown.png"

        initial_figs = len(plt.get_fignums())
        plot_drawdown(result, output_path, show=False)

        assert len(plt.get_fignums()) == initial_figs


# ============================================================================
# R-Distribution Tests
# ============================================================================


class TestRDistribution:
    """Test R-multiple distribution chart generation."""

    def test_r_distribution_creates_file(self, temp_chart_dir):
        """R-distribution plot creates PNG file."""
        result = create_sample_backtest_result()
        output_path = temp_chart_dir / "r_dist.png"

        plot_r_distribution(result, output_path, show=False)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_r_distribution_with_no_trades(self, temp_chart_dir, capsys):
        """R-distribution handles no trades gracefully."""
        result = BacktestResult(
            trades=[],
            equity_curve=create_sample_equity_curve(),
            metrics=create_sample_metrics(),
            initial_equity=10000.0,
            final_equity=10000.0,
        )
        output_path = temp_chart_dir / "r_dist.png"

        plot_r_distribution(result, output_path, show=False)

        # Should print message
        captured = capsys.readouterr()
        assert "No trades to plot" in captured.out

    def test_r_distribution_closes_figure(self, temp_chart_dir):
        """R-distribution doesn't leave figures open."""
        result = create_sample_backtest_result()
        output_path = temp_chart_dir / "r_dist.png"

        initial_figs = len(plt.get_fignums())
        plot_r_distribution(result, output_path, show=False)

        assert len(plt.get_fignums()) == initial_figs


# ============================================================================
# Complete Results Tests
# ============================================================================


class TestCompleteResults:
    """Test plot_backtest_results wrapper function."""

    def test_plot_backtest_results_creates_all_charts(self, temp_chart_dir):
        """plot_backtest_results creates all three charts."""
        result = create_sample_backtest_result()

        plot_backtest_results(result, temp_chart_dir, show=False)

        # All three files should exist
        assert (temp_chart_dir / "equity_curve.png").exists()
        assert (temp_chart_dir / "drawdown.png").exists()
        assert (temp_chart_dir / "r_distribution.png").exists()

    def test_plot_backtest_results_creates_directory(self, temp_chart_dir):
        """plot_backtest_results creates output directory if missing."""
        result = create_sample_backtest_result()
        nested_dir = temp_chart_dir / "nested" / "output"

        # Directory doesn't exist yet
        assert not nested_dir.exists()

        plot_backtest_results(result, nested_dir, show=False)

        # Directory should be created
        assert nested_dir.exists()
        assert (nested_dir / "equity_curve.png").exists()

    def test_plot_backtest_results_with_string_path(self, temp_chart_dir):
        """plot_backtest_results accepts string path."""
        result = create_sample_backtest_result()

        # Pass as string instead of Path
        plot_backtest_results(result, str(temp_chart_dir), show=False)

        assert (temp_chart_dir / "equity_curve.png").exists()


# ============================================================================
# Edge Cases
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_single_equity_point(self, temp_chart_dir):
        """Handle equity curve with single data point."""
        equity_curve = pd.DataFrame({
            "date": [pd.Timestamp("2023-01-01")],
            "equity": [10000.0],
            "cash": [10000.0],
            "positions": [0],
        })

        result = BacktestResult(
            trades=[],
            equity_curve=equity_curve,
            metrics=create_sample_metrics(),
            initial_equity=10000.0,
            final_equity=10000.0,
        )

        output_path = temp_chart_dir / "equity.png"

        # Should not crash
        plot_equity_curve(result, output_path, show=False)
        assert output_path.exists()

    def test_single_trade(self, temp_chart_dir):
        """Handle R-distribution with single trade."""
        single_trade = [create_sample_trades()[0]]

        result = BacktestResult(
            trades=single_trade,
            equity_curve=create_sample_equity_curve(),
            metrics=create_sample_metrics(),
            initial_equity=10000.0,
            final_equity=10600.0,
        )

        output_path = temp_chart_dir / "r_dist.png"

        # Should not crash
        plot_r_distribution(result, output_path, show=False)
        assert output_path.exists()

    def test_flat_equity_curve(self, temp_chart_dir):
        """Handle flat equity curve (no movement)."""
        equity_curve = pd.DataFrame({
            "date": pd.date_range(start="2023-01-01", periods=10),
            "equity": [10000.0] * 10,  # Flat
            "cash": [10000.0] * 10,
            "positions": [0] * 10,
        })

        result = BacktestResult(
            trades=[],
            equity_curve=equity_curve,
            metrics=PerformanceMetrics(
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                win_rate=0.0,
                total_pnl=0.0,
                avg_pnl=0.0,
                avg_winner=0.0,
                avg_loser=0.0,
                largest_winner=0.0,
                largest_loser=0.0,
                expectancy_r=0.0,
                avg_r_multiple=0.0,
                profit_factor=0.0,
                max_drawdown_pct=0.0,
                max_drawdown_duration_days=0,
                total_return_pct=0.0,
                annualized_return_pct=0.0,
                sharpe_ratio=0.0,
                avg_holding_days=0.0,
                max_holding_days=0,
                final_equity=10000.0,
                peak_equity=10000.0,
                strategy_metrics={},
            ),
            initial_equity=10000.0,
            final_equity=10000.0,
        )

        output_path = temp_chart_dir / "equity.png"

        # Should not crash
        plot_equity_curve(result, output_path, show=False)
        assert output_path.exists()

    def test_all_winning_trades(self, temp_chart_dir):
        """Handle R-distribution with all winners."""
        winning_trades = []
        for i in range(5):
            pos = Position(
                position_id=f"pos{i}",
                strategy="test",
                symbol=f"WIN{i}",
                direction=Direction.LONG,
                entry_date=date(2023, 1, 3),
                entry_price=100.0,
                shares=100,
                stop_price=95.0,
                target_price=110.0,
                risk_amount=500.0,
                status=PositionStatus.CLOSED,
            )
            trade = Trade(
                trade_id=f"trade{i}",
                position=pos,
                exit_date=date(2023, 1, 5),
                exit_price=108.0,
                exit_reason=ExitReason.TARGET_HIT,
                pnl=800.0,
                r_multiple=1.6,
                holding_days=2,
            )
            winning_trades.append(trade)

        result = BacktestResult(
            trades=winning_trades,
            equity_curve=create_sample_equity_curve(),
            metrics=create_sample_metrics(),
            initial_equity=10000.0,
            final_equity=14000.0,
        )

        output_path = temp_chart_dir / "r_dist.png"

        # Should not crash
        plot_r_distribution(result, output_path, show=False)
        assert output_path.exists()
