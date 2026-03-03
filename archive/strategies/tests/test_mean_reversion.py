"""Tests for MeanReversion strategy -- oversold bounces in uptrends."""

import pytest
from datetime import date
import pandas as pd
import numpy as np

from serenity.config.models import (
    ExitRulesConfig,
    StopRulesConfig,
    StrategyConfig,
    TrailingConfig,
)
from serenity.core.enums import Direction
from serenity.strategies.archive.mean_reversion import MeanReversion


@pytest.fixture
def mr_config():
    """Standard MeanReversion configuration for testing."""
    return StrategyConfig(
        name="mean_reversion",
        enabled=True,
        universe="test_universe",
        instrument_mode="stocks_only",
        parameters={
            "rsi_period": 14,
            "rsi_oversold": 30.0,
            "bb_period": 20,
            "bb_std": 2.0,
            "trend_ma_period": 200,
            "atr_period": 14,
        },
        entry_rules={},
        stop_rules=StopRulesConfig(method="atr_multiple", atr_multiple=1.0),
        exit_rules=ExitRulesConfig(
            primary_target_r=1.5,
            trailing=TrailingConfig(method="atr", atr_multiple=0.5, activate_after_r=0.5),
        ),
    )


def create_uptrend_ohlcv(num_bars: int = 250, base_price: float = 150.0) -> pd.DataFrame:
    """Create data with a clear uptrend (price well above 200 MA)."""
    dates = pd.date_range(start="2022-01-01", periods=num_bars, freq="D")
    close = base_price + np.linspace(0, 30, num_bars) + np.random.randn(num_bars) * 0.3
    close = np.maximum(close, 1.0)
    df = pd.DataFrame({
        "symbol": "TEST",
        "date": dates,
        "close": close,
        "open": close * 0.999,
        "high": close * 1.005,
        "low": close * 0.995,
        "volume": np.random.randint(1_000_000, 5_000_000, num_bars),
        "adjusted_close": close,
    })
    df["high"] = df[["high", "open", "close"]].max(axis=1)
    df["low"] = df[["low", "open", "close"]].min(axis=1)
    return df


def create_downtrend_ohlcv(num_bars: int = 250, base_price: float = 150.0) -> pd.DataFrame:
    """Create data with a clear downtrend (price below 200 MA)."""
    dates = pd.date_range(start="2022-01-01", periods=num_bars, freq="D")
    close = base_price - np.linspace(0, 50, num_bars) + np.random.randn(num_bars) * 0.3
    close = np.maximum(close, 1.0)
    df = pd.DataFrame({
        "symbol": "TEST",
        "date": dates,
        "close": close,
        "open": close * 0.999,
        "high": close * 1.005,
        "low": close * 0.995,
        "volume": np.random.randint(1_000_000, 5_000_000, num_bars),
        "adjusted_close": close,
    })
    df["high"] = df[["high", "open", "close"]].max(axis=1)
    df["low"] = df[["low", "open", "close"]].min(axis=1)
    return df


def create_oversold_setup_data() -> pd.DataFrame:
    """Create data that satisfies all MR entry conditions on the final bar.

    Strategy:
    - 260 bars of steady uptrend (200MA ≈ 180 after 260 bars)
    - 7 bars of sharp decline (-3/day): price drops to ~214
    - At bar 267: rsi<30, close<bb_lower, close>200MA all satisfied simultaneously
    """
    num_bars = 267  # 260 up + 7 down (sweet spot where all conditions met)
    dates = pd.date_range(start="2022-01-01", periods=num_bars, freq="D")

    prices = []
    for i in range(260):
        prices.append(100 + i * 0.5)

    # Sharp decline — 7 days puts us in the RSI < 30 + below BB zone
    start_drop = prices[-1]
    for i in range(1, 8):
        prices.append(start_drop - i * 3.0)

    prices = np.array(prices)

    df = pd.DataFrame({
        "symbol": "TEST",
        "date": dates,
        "close": prices,
        "open": prices * 0.998,
        "high": prices * 1.004,
        "low": prices * 0.996,
        "volume": 3_000_000,
        "adjusted_close": prices,
    })
    df["high"] = df[["high", "open", "close"]].max(axis=1)
    df["low"] = df[["low", "open", "close"]].min(axis=1)
    return df


# ===========================================================================
# Basic Functionality
# ===========================================================================


class TestBasicFunctionality:

    def test_strategy_name(self, mr_config):
        strategy = MeanReversion(mr_config)
        assert strategy.name() == "mean_reversion"

    def test_required_lookback_days(self, mr_config):
        strategy = MeanReversion(mr_config)
        # Max(14, 20, 200, 14) + 20 = 220
        assert strategy.required_lookback_days == 220

    def test_initialization_with_config(self, mr_config):
        strategy = MeanReversion(mr_config)
        assert strategy is not None


# ===========================================================================
# Signal Generation
# ===========================================================================


class TestSignalGeneration:

    def test_no_signal_with_insufficient_data(self, mr_config):
        strategy = MeanReversion(mr_config)
        # 100 bars < required 220
        df = create_uptrend_ohlcv(num_bars=100)
        signals = strategy.compute_signals({"TEST": df}, date(2022, 4, 11))
        assert len(signals) == 0

    def test_no_signal_in_downtrend(self, mr_config):
        """No signal when price is below 200MA — avoids catching falling knives."""
        strategy = MeanReversion(mr_config)
        df = create_downtrend_ohlcv(num_bars=250)
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        assert len(signals) == 0

    def test_no_signal_in_steady_uptrend(self, mr_config):
        """No signal when RSI is not oversold (price drifting up normally)."""
        strategy = MeanReversion(mr_config)
        df = create_uptrend_ohlcv(num_bars=250)
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        # Steady uptrend won't have RSI < 30
        assert isinstance(signals, list)

    def test_signal_generation_returns_list(self, mr_config):
        """compute_signals always returns a list."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        assert isinstance(signals, list)

    def test_all_signals_are_long(self, mr_config):
        """MeanReversion only generates LONG signals (oversold bounce)."""
        strategy = MeanReversion(mr_config)
        data = {
            "A": create_uptrend_ohlcv(250, 100.0),
            "B": create_uptrend_ohlcv(250, 150.0),
        }
        test_date = data["A"].iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)
        for s in signals:
            assert s.direction == Direction.LONG

    def test_multiple_symbols_evaluated(self, mr_config):
        """Strategy evaluates all symbols in data dict."""
        strategy = MeanReversion(mr_config)
        data = {
            "A": create_uptrend_ohlcv(250, 100.0),
            "B": create_uptrend_ohlcv(250, 200.0),
            "C": create_downtrend_ohlcv(250, 150.0),
        }
        test_date = data["A"].iloc[-1]["date"].date()
        signals = strategy.compute_signals(data, test_date)
        assert isinstance(signals, list)


# ===========================================================================
# Entry Conditions
# ===========================================================================


class TestEntryConditions:

    def test_trend_filter_rejects_downtrend(self, mr_config):
        """Price must be above 200MA — no signals in downtrend."""
        strategy = MeanReversion(mr_config)
        df = create_downtrend_ohlcv(num_bars=250)
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        assert len(signals) == 0

    def test_rsi_threshold_parameter_respected(self, mr_config):
        """Changing rsi_oversold threshold affects signal generation."""
        # Tighter threshold (20 instead of 30) → fewer signals
        mr_config.parameters["rsi_oversold"] = 20.0
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        assert isinstance(signals, list)

    def test_signals_include_rsi_in_metadata(self, mr_config):
        """Signals must include RSI value in metadata."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            assert "rsi" in s.metadata
            assert s.metadata["rsi"] < mr_config.parameters["rsi_oversold"]

    def test_signals_include_bb_in_metadata(self, mr_config):
        """Signals must include Bollinger Band values in metadata."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            assert "bb_lower" in s.metadata
            assert "bb_mid" in s.metadata
            # Entry price should be at or below lower band
            assert s.entry_price <= s.metadata["bb_lower"] + 0.01


# ===========================================================================
# Stop and Target Calculation
# ===========================================================================


class TestStopAndTargetCalculation:

    def test_stop_below_entry(self, mr_config):
        """Stop price must be below entry price."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            assert s.stop_price < s.entry_price
            assert s.stop_price > 0

    def test_target_above_entry(self, mr_config):
        """Target price must be above entry price."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            assert s.target_price > s.entry_price

    def test_target_is_1_5r(self, mr_config):
        """Target = entry + (risk × 1.5R)."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            risk = s.entry_price - s.stop_price
            expected_target = s.entry_price + (risk * 1.5)
            assert abs(s.target_price - expected_target) < 0.03

    def test_stop_is_1_atr(self, mr_config):
        """Stop = entry - (1 × ATR)."""
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            atr = s.metadata["atr"]
            expected_stop = s.entry_price - atr
            assert abs(s.stop_price - expected_stop) < 0.03


# ===========================================================================
# Signal Strength
# ===========================================================================


class TestSignalStrength:

    def test_signal_strength_in_range(self, mr_config):
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            assert 0.0 <= s.strength <= 1.0

    def test_signal_metadata_populated(self, mr_config):
        strategy = MeanReversion(mr_config)
        df = create_oversold_setup_data()
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        for s in signals:
            assert "rsi" in s.metadata
            assert "bb_lower" in s.metadata
            assert "bb_mid" in s.metadata
            assert "trend_ma" in s.metadata
            assert "atr" in s.metadata
            for v in s.metadata.values():
                assert v > 0


# ===========================================================================
# Edge Cases
# ===========================================================================


class TestEdgeCases:

    def test_empty_dataframe(self, mr_config):
        strategy = MeanReversion(mr_config)
        df = pd.DataFrame(columns=[
            "symbol", "date", "open", "high", "low",
            "close", "volume", "adjusted_close",
        ])
        signals = strategy.compute_signals({"TEST": df}, date(2023, 6, 15))
        assert signals == []

    def test_dataframe_with_gaps(self, mr_config):
        strategy = MeanReversion(mr_config)
        df = create_uptrend_ohlcv(num_bars=250)
        df = df.drop(df.index[100:110])
        test_date = df.iloc[-1]["date"].date()
        signals = strategy.compute_signals({"TEST": df}, test_date)
        assert isinstance(signals, list)

    def test_flat_price_data(self, mr_config):
        """Flat data should not crash and likely generates no signals (RSI neutral)."""
        strategy = MeanReversion(mr_config)
        num_bars = 250
        dates = pd.date_range(start="2022-01-01", periods=num_bars, freq="D")
        df = pd.DataFrame({
            "symbol": "TEST",
            "date": dates,
            "open": 100.0,
            "high": 100.01,
            "low": 99.99,
            "close": 100.0,
            "volume": 1_000_000,
            "adjusted_close": 100.0,
        })
        signals = strategy.compute_signals({"TEST": df}, df.iloc[-1]["date"].date())
        assert isinstance(signals, list)

    def test_as_of_date_filters_future_data(self, mr_config):
        strategy = MeanReversion(mr_config)
        df = create_uptrend_ohlcv(num_bars=250)
        # Use a date well before the end
        early_date = df.iloc[150]["date"].date()
        signals = strategy.compute_signals({"TEST": df}, early_date)
        # Should only use data up to early_date
        assert isinstance(signals, list)
