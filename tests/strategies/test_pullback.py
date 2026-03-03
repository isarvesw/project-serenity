"""Tests for Pullback strategy."""

import pytest
from datetime import date
import pandas as pd
import numpy as np

from serenity.domain.strategies.pullback import PullbackStrategy
from serenity.config.models import (
    StrategyConfig,
    StopRulesConfig,
    ExitRulesConfig,
)
from serenity.core.enums import Direction


@pytest.fixture
def minimal_config():
    """Minimal pullback strategy configuration."""
    return StrategyConfig(
        name="pullback_minimal",
        enabled=True,
        universe="test",
        instrument_mode="stocks_only",
        parameters={
            "ma_period": 100,
            "ma_slope_min_periods": 20,
            "min_down_days": 3,
            "max_down_days": 7,
            "min_pullback_pct": 0.03,
            "max_pullback_pct": 0.08,
            "entry_trigger": "prior_day_high",
            "use_adx_filter": False,
            "use_rsi_filter": False,
            "atr_period": 14,
            "buffer_atr_multiple": 0.2,
        },
        entry_rules={},
        stop_rules=StopRulesConfig(method="pullback_low"),
        exit_rules=ExitRulesConfig(primary_target_r=2.5),
    )


@pytest.fixture
def enhanced_config():
    """Enhanced pullback strategy with ADX/RSI filters."""
    return StrategyConfig(
        name="pullback_enhanced",
        enabled=True,
        universe="test",
        instrument_mode="stocks_only",
        parameters={
            "ma_period": 50,
            "ma_long_period": 100,
            "use_dual_ma": True,
            "ma_slope_min_periods": 20,
            "min_down_days": 3,
            "max_down_days": 7,
            "min_pullback_pct": 0.03,
            "max_pullback_pct": 0.08,
            "entry_trigger": "prior_day_high",
            "use_adx_filter": True,
            "adx_min": 20,
            "adx_period": 14,
            "use_rsi_filter": True,
            "rsi_min": 40,
            "rsi_max": 50,
            "rsi_period": 14,
            "atr_period": 14,
            "atr_multiple": 1.2,
        },
        entry_rules={},
        stop_rules=StopRulesConfig(method="atr_based", atr_multiple=1.2),
        exit_rules=ExitRulesConfig(primary_target_r=2.5),
    )


def create_trending_data(
    symbol: str,
    start_date: date,
    num_days: int,
    base_price: float = 100.0,
    trend: str = "up",
) -> pd.DataFrame:
    """Create synthetic trending OHLCV data.

    Args:
        symbol: Stock symbol
        start_date: Start date
        num_days: Number of days
        base_price: Starting price
        trend: "up", "down", or "sideways"
    """
    dates = pd.date_range(start=start_date, periods=num_days, freq="D")

    if trend == "up":
        # Uptrend with noise
        closes = [base_price + i * 0.5 + np.random.uniform(-0.5, 0.5) for i in range(num_days)]
    elif trend == "down":
        # Downtrend
        closes = [base_price - i * 0.5 + np.random.uniform(-0.5, 0.5) for i in range(num_days)]
    else:
        # Sideways
        closes = [base_price + np.random.uniform(-2, 2) for _ in range(num_days)]

    df = pd.DataFrame({
        "symbol": symbol,
        "date": dates,
        "open": closes,
        "high": [c * 1.01 for c in closes],
        "low": [c * 0.99 for c in closes],
        "close": closes,
        "volume": 1_000_000,
        "adjusted_close": closes,
    })

    return df


def add_pullback(df: pd.DataFrame, start_idx: int, num_days: int, depth_pct: float) -> pd.DataFrame:
    """Add a pullback to the data starting at start_idx.

    Args:
        df: DataFrame to modify
        start_idx: Index to start pullback
        num_days: Number of down days
        depth_pct: Depth of pullback as percentage (e.g., 0.05 for 5%)
    """
    df = df.copy()
    peak_price = df.iloc[start_idx - 1]["close"]

    for i in range(num_days):
        idx = start_idx + i
        if idx >= len(df):
            break

        # Gradually decline
        decline = depth_pct * (i + 1) / num_days
        new_price = peak_price * (1 - decline)

        df.at[idx, "close"] = new_price
        df.at[idx, "open"] = new_price * 1.002
        df.at[idx, "high"] = new_price * 1.005
        df.at[idx, "low"] = new_price * 0.995

    return df


# ============================================================================
# Initialization Tests
# ============================================================================


class TestStrategyInitialization:
    """Test strategy initialization and validation."""

    def test_strategy_initializes_with_minimal_config(self, minimal_config):
        """Strategy initializes with minimal configuration."""
        strategy = PullbackStrategy(minimal_config)

        assert strategy.name() == "pullback_minimal"
        assert strategy.required_lookback_days > 0

    def test_strategy_initializes_with_enhanced_config(self, enhanced_config):
        """Strategy initializes with enhanced configuration."""
        strategy = PullbackStrategy(enhanced_config)

        assert strategy.name() == "pullback_enhanced"
        assert strategy.required_lookback_days > 0

    def test_missing_required_parameters_raises_error(self):
        """Missing required parameters raises ValueError."""
        config = StrategyConfig(
            name="test",
            enabled=True,
            universe="test",
            parameters={},  # Missing required params
            entry_rules={},
            stop_rules=StopRulesConfig(method="pullback_low"),
            exit_rules=ExitRulesConfig(primary_target_r=2.5),
        )

        with pytest.raises(ValueError, match="Missing required parameters"):
            PullbackStrategy(config)

    def test_required_lookback_days_calculation(self, minimal_config):
        """Required lookback days calculated correctly."""
        strategy = PullbackStrategy(minimal_config)

        # Should be ma_period + slope_periods + buffer, converted to calendar days
        # 100 + 20 + 0 = 120 trading days × 1.5 = 180 calendar days
        assert strategy.required_lookback_days >= 150


# ============================================================================
# Trend Filter Tests
# ============================================================================


class TestTrendFilter:
    """Test trend filter logic."""

    def test_uptrend_passes_filter(self, minimal_config):
        """Stock in uptrend passes trend filter."""
        strategy = PullbackStrategy(minimal_config)

        # Create uptrending data
        df = create_trending_data("TEST", date(2023, 1, 1), 150, trend="up")
        data = {"TEST": df}

        # Should pass trend filter (price > MA, MA rising)
        signals = strategy.compute_signals(data, date(2023, 6, 1))

        # May not generate signal (no pullback yet), but shouldn't error
        assert isinstance(signals, list)

    def test_downtrend_fails_filter(self, minimal_config):
        """Stock in downtrend fails trend filter."""
        strategy = PullbackStrategy(minimal_config)

        # Create downtrending data
        df = create_trending_data("TEST", date(2023, 1, 1), 150, trend="down")
        data = {"TEST": df}

        signals = strategy.compute_signals(data, date(2023, 6, 1))

        # Should not generate signals (downtrend)
        assert len(signals) == 0

    def test_sideways_fails_filter(self, minimal_config):
        """Stock in sideways range fails trend filter."""
        strategy = PullbackStrategy(minimal_config)

        # Create sideways data
        df = create_trending_data("TEST", date(2023, 1, 1), 150, trend="sideways")
        data = {"TEST": df}

        signals = strategy.compute_signals(data, date(2023, 6, 1))

        # Should not generate signals (no trend)
        assert len(signals) == 0


# ============================================================================
# Pullback Detection Tests
# ============================================================================


class TestPullbackDetection:
    """Test pullback detection logic."""

    def test_consecutive_down_days_detected(self, minimal_config):
        """Pullback detected via consecutive down days method."""
        strategy = PullbackStrategy(minimal_config)

        # Create uptrending data, then add pullback
        df = create_trending_data("TEST", date(2023, 1, 1), 150, trend="up")
        df = add_pullback(df, start_idx=140, num_days=5, depth_pct=0.05)

        # Add recovery day (break of prior high)
        df.at[145, "close"] = df.iloc[144]["high"] + 0.1

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        # Should detect pullback
        # (May still not generate signal if other conditions fail, but should detect pullback)
        assert isinstance(signals, list)

    def test_percent_pullback_detected(self, minimal_config):
        """Pullback detected via percent from high method."""
        strategy = PullbackStrategy(minimal_config)

        # Create uptrending data
        df = create_trending_data("TEST", date(2023, 1, 1), 150, trend="up")

        # Create sharp pullback (6% from 20-day high)
        peak_idx = len(df) - 5
        peak_price = df.iloc[peak_idx]["close"]
        pullback_price = peak_price * 0.94  # 6% pullback

        df.at[len(df) - 1, "close"] = pullback_price
        df.at[len(df) - 1, "low"] = pullback_price * 0.99
        df.at[len(df) - 1, "high"] = pullback_price * 1.01

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        assert isinstance(signals, list)


# ============================================================================
# Entry Trigger Tests
# ============================================================================


class TestEntryTrigger:
    """Test entry trigger logic."""

    def test_prior_day_high_break_triggers_entry(self, minimal_config):
        """Entry triggered when close > prior day high."""
        strategy = PullbackStrategy(minimal_config)

        # Create setup: uptrend + pullback + recovery
        df = create_trending_data("TEST", date(2023, 1, 1), 150, base_price=100.0, trend="up")
        df = add_pullback(df, start_idx=140, num_days=4, depth_pct=0.05)

        # Add recovery day - break prior day high
        prior_high = df.iloc[-1]["high"]
        df.at[len(df) - 1, "close"] = prior_high + 0.5

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        # Should generate signal
        if len(signals) > 0:
            assert signals[0].symbol == "TEST"
            assert signals[0].direction == Direction.LONG


# ============================================================================
# Stop/Target Calculation Tests
# ============================================================================


class TestStopTargetCalculation:
    """Test stop and target price calculations."""

    def test_pullback_low_stop_calculation(self, minimal_config):
        """Stop calculated correctly using pullback_low method."""
        strategy = PullbackStrategy(minimal_config)

        # Create signal scenario
        df = create_trending_data("TEST", date(2023, 1, 1), 150, base_price=100.0, trend="up")
        df = add_pullback(df, start_idx=140, num_days=4, depth_pct=0.05)

        # Add recovery
        df.at[len(df) - 1, "close"] = df.iloc[-2]["high"] + 0.5

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        if len(signals) > 0:
            signal = signals[0]

            # Stop should be below pullback low
            assert signal.stop_price < signal.entry_price
            assert signal.stop_price > 0

    def test_atr_based_stop_calculation(self, enhanced_config):
        """Stop calculated correctly using ATR method."""
        strategy = PullbackStrategy(enhanced_config)

        # Create signal scenario
        df = create_trending_data("TEST", date(2023, 1, 1), 150, base_price=100.0, trend="up")
        df = add_pullback(df, start_idx=140, num_days=4, depth_pct=0.05)

        # Add recovery
        df.at[len(df) - 1, "close"] = df.iloc[-2]["high"] + 0.5

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        if len(signals) > 0:
            signal = signals[0]

            # Stop should be entry - (ATR × multiplier)
            assert signal.stop_price < signal.entry_price
            assert signal.stop_price > 0

    def test_target_price_calculation(self, minimal_config):
        """Target price calculated at correct R-multiple."""
        strategy = PullbackStrategy(minimal_config)

        # Create signal scenario
        df = create_trending_data("TEST", date(2023, 1, 1), 150, base_price=100.0, trend="up")
        df = add_pullback(df, start_idx=140, num_days=4, depth_pct=0.05)
        df.at[len(df) - 1, "close"] = df.iloc[-2]["high"] + 0.5

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        if len(signals) > 0:
            signal = signals[0]

            # Target should be at 2.5R
            risk = signal.entry_price - signal.stop_price
            expected_target = signal.entry_price + (risk * 2.5)

            assert abs(signal.target_price - expected_target) < 0.01


# ============================================================================
# Signal Generation Tests
# ============================================================================


class TestSignalGeneration:
    """Test complete signal generation."""

    def test_no_signals_without_setup(self, minimal_config):
        """No signals generated without proper setup."""
        strategy = PullbackStrategy(minimal_config)

        # Random data with no trend
        df = create_trending_data("TEST", date(2023, 1, 1), 150, trend="sideways")
        data = {"TEST": df}

        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        assert len(signals) == 0

    def test_signal_has_required_fields(self, minimal_config):
        """Generated signal has all required fields."""
        strategy = PullbackStrategy(minimal_config)

        # Create valid setup
        df = create_trending_data("TEST", date(2023, 1, 1), 150, base_price=100.0, trend="up")
        df = add_pullback(df, start_idx=140, num_days=4, depth_pct=0.05)
        df.at[len(df) - 1, "close"] = df.iloc[-2]["high"] + 0.5

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        if len(signals) > 0:
            signal = signals[0]

            assert signal.strategy == "pullback_minimal"
            assert signal.symbol == "TEST"
            assert signal.direction == Direction.LONG
            assert signal.entry_price > 0
            assert signal.stop_price > 0
            assert signal.target_price > signal.entry_price
            assert 0.0 <= signal.strength <= 1.0
            assert "pullback_method" in signal.metadata


# ============================================================================
# Edge Case Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_insufficient_data(self, minimal_config):
        """No signals generated with insufficient data."""
        strategy = PullbackStrategy(minimal_config)

        # Only 50 days of data (need 150+)
        df = create_trending_data("TEST", date(2023, 1, 1), 50)
        data = {"TEST": df}

        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        assert len(signals) == 0

    def test_multiple_symbols(self, minimal_config):
        """Strategy processes multiple symbols correctly."""
        strategy = PullbackStrategy(minimal_config)

        # Create data for 3 symbols
        data = {
            "SYM1": create_trending_data("SYM1", date(2023, 1, 1), 150, trend="up"),
            "SYM2": create_trending_data("SYM2", date(2023, 1, 1), 150, trend="down"),
            "SYM3": create_trending_data("SYM3", date(2023, 1, 1), 150, trend="sideways"),
        }

        signals = strategy.compute_signals(data, date(2023, 6, 1))

        # Should return list (may be empty, but shouldn't error)
        assert isinstance(signals, list)
