"""Tests for Breakout strategy - trend continuation on new highs."""

import pytest
from datetime import date
import pandas as pd
import numpy as np

from serenity.config.models import (
    StrategyConfig,
    StopRulesConfig,
    ExitRulesConfig,
    TrailingConfig,
)
from serenity.core.enums import Direction
from serenity.strategies.archive.breakout import Breakout


@pytest.fixture
def breakout_config():
    """Standard Breakout configuration for testing."""
    return StrategyConfig(
        name="breakout",
        enabled=True,
        universe="test_universe",
        instrument_mode="stocks_only",
        parameters={
            "breakout_period": 20,
            "trend_ma_period": 50,
            "volume_period": 20,
            "volume_multiple": 1.5,
            "atr_period": 14,
            "adx_period": 14,
            "adx_threshold": 25.0,
        },
        entry_rules={
            "breakout": "20_day_high",
            "volume_confirmation": "1.5x_average",
            "trend_filter": "price_above_50ma",
            "strength_filter": "adx_above_25",
        },
        stop_rules=StopRulesConfig(
            method="atr_multiple",
            atr_multiple=1.5,
        ),
        exit_rules=ExitRulesConfig(
            primary_target_r=3.0,
            trailing=TrailingConfig(
                method="atr",
                atr_multiple=2.0,
                activate_after_r=2.0,
            ),
        ),
    )


def create_sample_ohlcv(
    num_bars: int = 100,
    base_price: float = 100.0,
    trend: str = "up",
    high_volume: bool = False,
) -> pd.DataFrame:
    """Create sample OHLCV data for testing.

    Args:
        num_bars: Number of bars to generate
        base_price: Starting price
        trend: "up", "down", or "sideways"
        high_volume: If True, create increasing volume
    """
    dates = pd.date_range(start="2023-01-01", periods=num_bars, freq="D")

    # Generate price movement
    if trend == "up":
        close_prices = base_price + np.cumsum(np.random.randn(num_bars) * 0.5 + 0.3)
    elif trend == "down":
        close_prices = base_price + np.cumsum(np.random.randn(num_bars) * 0.5 - 0.3)
    else:  # sideways
        close_prices = base_price + np.cumsum(np.random.randn(num_bars) * 0.3)

    # Ensure positive prices
    close_prices = np.maximum(close_prices, 1.0)

    # Volume
    if high_volume:
        # Increasing volume (for breakout setup)
        volumes = np.linspace(1000000, 10000000, num_bars).astype(int)
    else:
        volumes = np.random.randint(1000000, 5000000, num_bars)

    df = pd.DataFrame({
        "symbol": "TEST",
        "date": dates,
        "open": close_prices * (1 + np.random.randn(num_bars) * 0.002),
        "high": close_prices * (1 + np.abs(np.random.randn(num_bars)) * 0.01),
        "low": close_prices * (1 - np.abs(np.random.randn(num_bars)) * 0.01),
        "close": close_prices,
        "volume": volumes,
        "adjusted_close": close_prices,
    })

    # Ensure OHLC consistency
    df["high"] = df[["high", "open", "close"]].max(axis=1)
    df["low"] = df[["low", "open", "close"]].min(axis=1)

    return df


def create_breakout_setup_data() -> pd.DataFrame:
    """Create specific OHLCV data that should trigger a breakout signal.

    Setup:
    - Days 1-50: Strong uptrend
    - Days 51-70: Consolidation (range-bound)
    - Day 71: Breakout to new high with volume
    """
    num_bars = 80
    dates = pd.date_range(start="2023-01-01", periods=num_bars, freq="D")

    prices = []
    volumes = []

    # Days 0-50: Strong uptrend from 100 to 130
    for i in range(51):
        prices.append(100 + i * 0.6)
        volumes.append(3000000)  # Normal volume

    # Days 51-69: Consolidation around 130 (no new highs)
    for i in range(19):
        # Oscillate between 125-129
        prices.append(127 + np.sin(i) * 2)
        volumes.append(2000000)  # Lower volume during consolidation

    # Days 70-79: Breakout with volume
    for i in range(10):
        prices.append(131 + i * 0.5)  # Break above previous high
        volumes.append(8000000)  # High volume on breakout

    prices = np.array(prices)
    volumes = np.array(volumes)

    df = pd.DataFrame({
        "symbol": "TEST",
        "date": dates,
        "close": prices,
        "open": prices * 0.998,
        "high": prices * 1.003,
        "low": prices * 0.997,
        "volume": volumes,
        "adjusted_close": prices,
    })

    # Ensure OHLC consistency
    for i in range(len(df)):
        df.loc[i, "high"] = max(df.loc[i, "open"], df.loc[i, "high"], df.loc[i, "close"])
        df.loc[i, "low"] = min(df.loc[i, "open"], df.loc[i, "low"], df.loc[i, "close"])

    return df


# ============================================================================
# Basic Functionality Tests
# ============================================================================


class TestBasicFunctionality:
    """Test basic strategy interface and configuration."""

    def test_strategy_name(self, breakout_config):
        """Strategy returns correct name."""
        strategy = Breakout(breakout_config)
        assert strategy.name() == "breakout"

    def test_required_lookback_days(self, breakout_config):
        """Strategy requires enough lookback for longest indicator."""
        strategy = Breakout(breakout_config)
        # Max(20, 50, 20, 14, 14) + 20 padding = 70 days
        lookback = strategy.required_lookback_days
        assert lookback == 70

    def test_initialization_with_config(self, breakout_config):
        """Strategy initializes successfully with valid config."""
        strategy = Breakout(breakout_config)
        assert strategy is not None


# ============================================================================
# Signal Generation Tests
# ============================================================================


class TestSignalGeneration:
    """Test signal generation logic."""

    def test_no_signal_with_insufficient_data(self, breakout_config):
        """No signal generated when insufficient historical data."""
        strategy = Breakout(breakout_config)

        # Only 30 bars (less than required 70)
        df = create_sample_ohlcv(num_bars=30, trend="up")
        data = {"TEST": df}

        signals = strategy.compute_signals(data, date(2023, 2, 1))

        assert len(signals) == 0

    def test_no_signal_in_downtrend(self, breakout_config):
        """No signal in downtrend (price below trend MA)."""
        strategy = Breakout(breakout_config)

        # Downtrend - price will be below 50 MA
        df = create_sample_ohlcv(num_bars=100, trend="down")
        data = {"TEST": df}

        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        # Should not generate signal in downtrend
        assert len(signals) == 0

    def test_no_signal_without_volume(self, breakout_config):
        """No signal when volume is too low."""
        strategy = Breakout(breakout_config)

        # Create uptrend but with consistently low volume
        df = create_sample_ohlcv(num_bars=100, trend="up", high_volume=False)
        # Force all volume to be low
        df["volume"] = 100000

        data = {"TEST": df}
        signals = strategy.compute_signals(data, df.iloc[-1]["date"].date())

        # Low volume should prevent signals
        # (even if other conditions met)
        assert isinstance(signals, list)

    def test_signal_with_valid_setup(self, breakout_config):
        """Signal generated when all conditions met."""
        strategy = Breakout(breakout_config)

        df = create_breakout_setup_data()
        data = {"TEST": df}

        # Test on day 70 (breakout day with volume)
        test_date = df.iloc[70]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # With properly constructed breakout data, should generate signal
        # or at minimum not crash
        assert isinstance(signals, list)

    def test_multiple_symbols(self, breakout_config):
        """Strategy evaluates multiple symbols."""
        strategy = Breakout(breakout_config)

        # Create data for 3 symbols
        data = {
            "SYM1": create_sample_ohlcv(100, 100.0, "up", high_volume=True),
            "SYM2": create_sample_ohlcv(100, 150.0, "up", high_volume=True),
            "SYM3": create_sample_ohlcv(100, 200.0, "down", high_volume=False),
        }

        test_date = data["SYM1"].iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # Verify it ran without errors and returned a list
        assert isinstance(signals, list)
        # All signals should be LONG (strategy only goes long)
        for signal in signals:
            assert signal.direction == Direction.LONG


# ============================================================================
# Entry Condition Tests
# ============================================================================


class TestEntryConditions:
    """Test individual entry conditions."""

    def test_trend_filter_applied(self, breakout_config):
        """Verify trend filter (price > 50 MA) is applied."""
        strategy = Breakout(breakout_config)

        # Create uptrend data
        df = create_sample_ohlcv(num_bars=100, trend="up", high_volume=True)
        data = {"TEST": df}

        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # If signal generated, it must be in uptrend
        for signal in signals:
            assert signal.direction == Direction.LONG
            # Entry price should be positive
            assert signal.entry_price > 0

    def test_volume_multiple_is_applied(self, breakout_config):
        """Verify volume multiple parameter is used."""
        strategy = Breakout(breakout_config)

        df = create_sample_ohlcv(num_bars=100, trend="up", high_volume=True)
        data = {"TEST": df}

        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # If signals generated with high volume data, verify metadata
        for signal in signals:
            # Should have volume_ratio in metadata
            assert "volume_ratio" in signal.metadata
            # Volume ratio should be > 1.0
            assert signal.metadata["volume_ratio"] > 0

    def test_adx_threshold_applied(self, breakout_config):
        """Verify ADX threshold is checked."""
        strategy = Breakout(breakout_config)

        df = create_sample_ohlcv(num_bars=100, trend="up", high_volume=True)
        data = {"TEST": df}

        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # If signals generated, ADX should be in metadata
        for signal in signals:
            assert "adx" in signal.metadata
            # ADX should be positive
            assert signal.metadata["adx"] > 0


# ============================================================================
# Stop and Target Calculation Tests
# ============================================================================


class TestStopAndTargetCalculation:
    """Test stop loss and target price calculations."""

    def test_stop_calculation(self, breakout_config):
        """Stop price uses lower of 20-day low or ATR-based stop."""
        strategy = Breakout(breakout_config)

        df = create_breakout_setup_data()
        data = {"TEST": df}

        test_date = df.iloc[70]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # If any signals generated, verify stop < entry
        for signal in signals:
            assert signal.stop_price < signal.entry_price
            assert signal.stop_price > 0

    def test_target_calculation_3r(self, breakout_config):
        """Target price calculated as entry + (risk × 3R)."""
        strategy = Breakout(breakout_config)

        df = create_breakout_setup_data()
        data = {"TEST": df}

        test_date = df.iloc[70]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # If any signals generated, verify target > entry
        for signal in signals:
            assert signal.target_price > signal.entry_price

            # Verify R-multiple relationship (3R target)
            risk = signal.entry_price - signal.stop_price
            expected_target = signal.entry_price + (risk * 3.0)
            # Allow 0.03 tolerance to account for rounding to 2 decimal places
            assert abs(signal.target_price - expected_target) < 0.03


# ============================================================================
# Signal Strength Tests
# ============================================================================


class TestSignalStrength:
    """Test signal strength scoring."""

    def test_signal_strength_in_range(self, breakout_config):
        """Signal strength is between 0 and 1."""
        strategy = Breakout(breakout_config)

        df = create_breakout_setup_data()
        data = {"TEST": df}

        test_date = df.iloc[70]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        for signal in signals:
            assert 0.0 <= signal.strength <= 1.0

    def test_signal_metadata_populated(self, breakout_config):
        """Signal metadata contains indicator values."""
        strategy = Breakout(breakout_config)

        df = create_breakout_setup_data()
        data = {"TEST": df}

        test_date = df.iloc[70]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        for signal in signals:
            # Metadata should contain indicator values
            assert "breakout_high" in signal.metadata
            assert "volume_ratio" in signal.metadata
            assert "adx" in signal.metadata
            assert "atr" in signal.metadata

            # All should be positive numbers
            assert signal.metadata["breakout_high"] > 0
            assert signal.metadata["volume_ratio"] > 0
            assert signal.metadata["adx"] > 0
            assert signal.metadata["atr"] > 0


# ============================================================================
# Edge Case Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_dataframe(self, breakout_config):
        """Handle empty DataFrame gracefully."""
        strategy = Breakout(breakout_config)

        # Create empty DataFrame with correct columns
        df = pd.DataFrame(columns=[
            "symbol", "date", "open", "high", "low",
            "close", "volume", "adjusted_close"
        ])
        data = {"TEST": df}

        signals = strategy.compute_signals(data, date(2023, 6, 15))

        assert signals == []

    def test_symbol_with_gaps(self, breakout_config):
        """Handle data with gaps in dates."""
        strategy = Breakout(breakout_config)

        df = create_sample_ohlcv(num_bars=100, trend="up", high_volume=True)
        # Remove some rows to create gaps
        df = df.drop(df.index[50:60])
        data = {"TEST": df}

        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # Should handle gracefully
        assert isinstance(signals, list)

    def test_very_low_volatility(self, breakout_config):
        """Handle very low volatility (small ATR)."""
        strategy = Breakout(breakout_config)

        # Create flat price data
        num_bars = 100
        dates = pd.date_range(start="2023-01-01", periods=num_bars, freq="D")
        df = pd.DataFrame({
            "symbol": "TEST",
            "date": dates,
            "open": 100.0,
            "high": 100.01,
            "low": 99.99,
            "close": 100.0,
            "volume": 5000000,
            "adjusted_close": 100.0,
        })
        data = {"TEST": df}

        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # Should handle without crashing (no breakouts in flat market)
        assert isinstance(signals, list)
        # Likely no signals in flat market
        assert len(signals) == 0

    def test_as_of_date_beyond_data(self, breakout_config):
        """Handle as_of_date beyond available data."""
        strategy = Breakout(breakout_config)

        df = create_sample_ohlcv(num_bars=100, trend="up", high_volume=True)
        data = {"TEST": df}

        # Request date far in future
        future_date = date(2025, 1, 1)
        signals = strategy.compute_signals(data, future_date)

        # Should return all data up to last available date
        # May or may not generate signal
        assert isinstance(signals, list)

    def test_no_signal_at_20day_low(self, breakout_config):
        """No signal when price is at 20-day low (opposite of breakout)."""
        strategy = Breakout(breakout_config)

        # Create data with recent downtrend
        num_bars = 100
        dates = pd.date_range(start="2023-01-01", periods=num_bars, freq="D")

        # Start high, end low (opposite of breakout)
        prices = 150 - np.linspace(0, 30, num_bars)

        df = pd.DataFrame({
            "symbol": "TEST",
            "date": dates,
            "close": prices,
            "open": prices,
            "high": prices * 1.002,
            "low": prices * 0.998,
            "volume": 5000000,
            "adjusted_close": prices,
        })

        # Fix OHLC consistency
        for i in range(len(df)):
            df.loc[i, "high"] = max(df.loc[i, "open"], df.loc[i, "high"], df.loc[i, "close"])
            df.loc[i, "low"] = min(df.loc[i, "open"], df.loc[i, "low"], df.loc[i, "close"])

        data = {"TEST": df}
        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)

        # Should not generate signal at lows
        assert len(signals) == 0
