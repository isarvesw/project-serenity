"""Tests for BacktestEngine - event-driven backtest loop."""

import pytest
from datetime import date
from unittest.mock import Mock
import pandas as pd

from serenity.execution.backtest.engine import BacktestEngine, PortfolioState
from serenity.execution.backtest.simulator import FillSimulator
from serenity.config.models import (
    RiskConfig,
    SlippageConfig,
    CommissionsConfig,
    ClusterLimits,
    KillSwitchesConfig,
)
from serenity.core.enums import Direction, ExitReason, PositionStatus
from serenity.core.models import Signal
from serenity.domain.risk.engine import RiskEngine
from serenity.domain.strategies.base import Strategy


class MockStrategy(Strategy):
    """Mock strategy for testing that generates configurable signals."""

    def __init__(self, signals_to_generate=None):
        """
        Args:
            signals_to_generate: Dict mapping date -> list of signals to generate
        """
        self._signals = signals_to_generate or {}

    def name(self) -> str:
        return "mock_strategy"

    def compute_signals(self, data: dict[str, pd.DataFrame], as_of_date: date) -> list[Signal]:
        return self._signals.get(as_of_date, [])

    @property
    def required_lookback_days(self) -> int:
        return 20


@pytest.fixture
def basic_risk_config():
    """Minimal risk configuration for testing."""
    return RiskConfig(
        r_percent=0.01,
        max_heat_r=10.0,  # High to not interfere with tests
        cluster_limits=ClusterLimits(
            max_per_strategy=10,
            max_per_sector=10,
            max_same_direction=10,
        ),
        drawdown_throttle=[],
        kill_switches=KillSwitchesConfig(),
    )


@pytest.fixture
def fill_simulator():
    """Fill simulator for testing."""
    return FillSimulator(
        SlippageConfig(model="fixed", fixed_per_share=0.02),
        CommissionsConfig(model="zero"),
    )


def create_simple_data(symbol: str, start_date: date, num_days: int, base_price: float = 100.0):
    """Create simple OHLCV data for testing.

    Prices trend upward slightly to allow for profitable trades.
    """
    dates = pd.date_range(start=start_date, periods=num_days, freq="D")
    prices = [base_price + i * 0.1 for i in range(num_days)]

    df = pd.DataFrame({
        "symbol": symbol,
        "date": dates,
        "open": prices,
        "high": [p * 1.01 for p in prices],
        "low": [p * 0.99 for p in prices],
        "close": prices,
        "volume": 1000000,
        "adjusted_close": prices,
    })

    return df


# ============================================================================
# Portfolio State Tests
# ============================================================================


class TestPortfolioState:
    """Test PortfolioState tracking."""

    def test_initial_state(self):
        """Portfolio initializes with correct values."""
        portfolio = PortfolioState(equity=10000.0, cash=10000.0)

        assert portfolio.equity == 10000.0
        assert portfolio.cash == 10000.0
        assert len(portfolio.open_positions) == 0
        assert len(portfolio.closed_trades) == 0
        assert len(portfolio.equity_curve) == 0

    def test_peak_equity_calculation(self):
        """Peak equity calculated correctly from equity curve."""
        portfolio = PortfolioState(equity=10000.0, cash=10000.0)

        # Add equity snapshots
        portfolio.equity_curve = [
            {"date": date(2023, 1, 1), "equity": 10000.0},
            {"date": date(2023, 1, 2), "equity": 10500.0},  # Peak
            {"date": date(2023, 1, 3), "equity": 10200.0},
        ]

        assert portfolio.peak_equity == 10500.0


# ============================================================================
# Basic Engine Initialization Tests
# ============================================================================


class TestEngineInitialization:
    """Test backtest engine initialization."""

    def test_engine_initialization(self, basic_risk_config, fill_simulator):
        """Engine initializes with correct components."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)
        mock_strategy = MockStrategy()

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        assert engine is not None


# ============================================================================
# Signal to Trade Flow Tests
# ============================================================================


class TestSignalToTradeFlow:
    """Test the complete signal → trade flow."""

    def test_empty_backtest(self, basic_risk_config, fill_simulator):
        """Backtest with no signals returns initial equity."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)
        mock_strategy = MockStrategy(signals_to_generate={})

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        data = {"TEST": create_simple_data("TEST", date(2023, 1, 1), 10)}
        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        assert result.initial_equity == 10000.0
        assert result.final_equity == 10000.0
        assert len(result.trades) == 0

    def test_single_winning_trade(self, basic_risk_config, fill_simulator):
        """Single signal resulting in winning trade."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        # Generate signal on Jan 3 (first trading day) that hits target later
        signal = Signal(
            strategy="mock_strategy",
            symbol="TEST",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=95.0,  # -$5 risk
            target_price=110.0,  # +$10 target
            timestamp=date(2023, 1, 3),
            strength=0.8,
        )

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): [signal],
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        # Create data where price hits target on day 5
        df = create_simple_data("TEST", date(2023, 1, 1), 10, base_price=100.0)
        df.loc[5, "high"] = 111.0  # Trigger target hit
        data = {"TEST": df}

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        # Should have 1 completed trade
        assert len(result.trades) == 1
        trade = result.trades[0]

        # Trade should be profitable
        assert trade.pnl > 0
        assert trade.exit_reason == ExitReason.TARGET_HIT

    def test_single_losing_trade(self, basic_risk_config, fill_simulator):
        """Single signal resulting in losing trade (stop hit)."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        signal = Signal(
            strategy="mock_strategy",
            symbol="TEST",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=95.0,
            target_price=110.0,
            timestamp=date(2023, 1, 3),
            strength=0.8,
        )

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): [signal],
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        # Create data where price hits stop on day 4
        df = create_simple_data("TEST", date(2023, 1, 1), 10, base_price=100.0)
        df.loc[4, "low"] = 94.0  # Trigger stop hit
        data = {"TEST": df}

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        # Should have 1 completed trade
        assert len(result.trades) == 1
        trade = result.trades[0]

        # Trade should be a loss
        assert trade.pnl < 0
        assert trade.exit_reason == ExitReason.STOP_HIT


# ============================================================================
# Exit Logic Tests
# ============================================================================


class TestExitLogic:
    """Test stop and target exit logic."""

    def test_long_stop_hit(self, basic_risk_config, fill_simulator):
        """LONG position exits when low <= stop_price."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        signal = Signal(
            strategy="mock_strategy",
            symbol="TEST",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=95.0,
            target_price=110.0,
            timestamp=date(2023, 1, 3),
            strength=0.8,
        )

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): [signal],
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        df = create_simple_data("TEST", date(2023, 1, 1), 10, base_price=100.0)
        # Day 5: Price drops to stop
        df.loc[5, "low"] = 95.0
        df.loc[5, "close"] = 96.0
        data = {"TEST": df}

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        assert len(result.trades) == 1
        assert result.trades[0].exit_reason == ExitReason.STOP_HIT

    def test_long_target_hit(self, basic_risk_config, fill_simulator):
        """LONG position exits when high >= target_price."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        signal = Signal(
            strategy="mock_strategy",
            symbol="TEST",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=95.0,
            target_price=110.0,
            timestamp=date(2023, 1, 3),
            strength=0.8,
        )

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): [signal],
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        df = create_simple_data("TEST", date(2023, 1, 1), 10, base_price=100.0)
        # Day 5 (Jan 6): Price hits target
        df.loc[5, "high"] = 110.0
        df.loc[5, "close"] = 108.0
        data = {"TEST": df}

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        assert len(result.trades) == 1
        assert result.trades[0].exit_reason == ExitReason.TARGET_HIT


# ============================================================================
# Equity Tracking Tests
# ============================================================================


class TestEquityTracking:
    """Test equity and cash tracking."""

    def test_equity_updates_with_position_value(self, basic_risk_config, fill_simulator):
        """Equity = cash + position value."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        signal = Signal(
            strategy="mock_strategy",
            symbol="TEST",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=95.0,
            target_price=110.0,
            timestamp=date(2023, 1, 3),
            strength=0.8,
        )

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): [signal],
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        # Flat prices so position doesn't hit stop or target
        df = pd.DataFrame({
            "symbol": "TEST",
            "date": pd.date_range(start="2023-01-01", periods=10, freq="D"),
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
            "volume": 1000000,
            "adjusted_close": 100.0,
        })
        data = {"TEST": df}

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        # Should have equity curve with daily snapshots
        assert len(result.equity_curve) > 0

        # Final equity should be close to initial (no price movement)
        # Allow some deviation due to slippage
        assert abs(result.final_equity - result.initial_equity) < 200


# ============================================================================
# Multiple Positions Tests
# ============================================================================


class TestMultiplePositions:
    """Test handling multiple concurrent positions."""

    def test_multiple_symbols_same_day(self, basic_risk_config, fill_simulator):
        """Handle multiple signals on same day for different symbols."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        signals = [
            Signal(
                strategy="mock_strategy",
                symbol="SYM1",
                direction=Direction.LONG,
                entry_price=100.0,
                stop_price=95.0,
                target_price=110.0,
                timestamp=date(2023, 1, 3),
                strength=0.8,
            ),
            Signal(
                strategy="mock_strategy",
                symbol="SYM2",
                direction=Direction.LONG,
                entry_price=50.0,
                stop_price=48.0,
                target_price=55.0,
                timestamp=date(2023, 1, 3),
                strength=0.7,
            ),
        ]

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): signals,
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        data = {
            "SYM1": create_simple_data("SYM1", date(2023, 1, 1), 10, 100.0),
            "SYM2": create_simple_data("SYM2", date(2023, 1, 1), 10, 50.0),
        }

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        # Both signals should result in positions
        # (May or may not close depending on price action)
        assert len(result.equity_curve) > 0


# ============================================================================
# Edge Case Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_no_trading_days(self, basic_risk_config, fill_simulator):
        """Handle case with no trading days in range."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)
        mock_strategy = MockStrategy()

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        data = {"TEST": create_simple_data("TEST", date(2023, 1, 1), 1)}

        # Empty date range
        result = engine.run(data, date(2023, 6, 1), date(2023, 6, 1))

        # Should return valid result with initial equity
        assert result.initial_equity == 10000.0
        assert result.final_equity == 10000.0

    def test_signal_for_missing_symbol(self, basic_risk_config, fill_simulator):
        """Handle signal for symbol not in data."""
        risk_engine = RiskEngine(basic_risk_config, initial_equity=10000.0)

        signal = Signal(
            strategy="mock_strategy",
            symbol="MISSING",  # Not in data
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=95.0,
            target_price=110.0,
            timestamp=date(2023, 1, 3),
            strength=0.8,
        )

        mock_strategy = MockStrategy(signals_to_generate={
            date(2023, 1, 3): [signal],
        })

        engine = BacktestEngine(
            strategies=[mock_strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=10000.0,
        )

        data = {"TEST": create_simple_data("TEST", date(2023, 1, 1), 10)}

        result = engine.run(data, date(2023, 1, 1), date(2023, 1, 10))

        # Should handle gracefully - signal ignored
        assert len(result.trades) == 0
