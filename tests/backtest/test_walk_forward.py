"""Tests for walk-forward testing framework."""

import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
import pandas as pd

from serenity.execution.backtest.walk_forward import (
    WalkForwardResult,
    WalkForwardTester,
    WalkForwardWindow,
)
from serenity.config.models import (
    BacktestConfig,
    ClusterLimits,
    CommissionsConfig,
    KillSwitchesConfig,
    RiskConfig,
    SlippageConfig,
    WalkForwardConfig,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_mock_result(total_trades: int = 10, expectancy_r: float = 0.5, win_rate: float = 0.6):
    """Return a mock BacktestResult with the given metrics."""
    metrics = MagicMock()
    metrics.total_trades = total_trades
    metrics.expectancy_r = expectancy_r
    metrics.win_rate = win_rate
    metrics.profit_factor = 1.5
    result = MagicMock()
    result.metrics = metrics
    return result


def make_window(
    window_id: int = 1,
    is_exp: float | None = 0.5,
    oos_exp: float | None = 0.4,
) -> WalkForwardWindow:
    """Create a WalkForwardWindow with optional IS/OOS results."""
    w = WalkForwardWindow(
        window_id=window_id,
        is_start=date(2020, 1, 1),
        is_end=date(2021, 12, 31),
        oos_start=date(2022, 1, 1),
        oos_end=date(2022, 12, 31),
    )
    if is_exp is not None:
        w.is_result = make_mock_result(expectancy_r=is_exp)
    if oos_exp is not None:
        w.oos_result = make_mock_result(expectancy_r=oos_exp)
    return w


@pytest.fixture
def basic_backtest_config():
    return BacktestConfig(
        slippage=SlippageConfig(),
        commissions=CommissionsConfig(),
        walk_forward=WalkForwardConfig(
            is_window_days=365,
            oos_window_days=182,
            step_days=182,
        ),
    )


@pytest.fixture
def basic_risk_config():
    return RiskConfig(
        r_percent=0.01,
        max_heat_r=10.0,
        cluster_limits=ClusterLimits(
            max_per_strategy=10,
            max_per_sector=10,
            max_same_direction=10,
        ),
        drawdown_throttle=[],
        kill_switches=KillSwitchesConfig(),
    )


@pytest.fixture
def mock_strategy():
    strategy = MagicMock()
    strategy.name.return_value = "mock"
    strategy.required_lookback_days = 20
    strategy.compute_signals.return_value = []
    return strategy


# ===========================================================================
# WalkForwardWindow Tests
# ===========================================================================


class TestWalkForwardWindow:

    def test_window_stores_dates(self):
        w = WalkForwardWindow(
            window_id=1,
            is_start=date(2020, 1, 1),
            is_end=date(2021, 12, 31),
            oos_start=date(2022, 1, 1),
            oos_end=date(2022, 12, 31),
        )
        assert w.window_id == 1
        assert w.is_start == date(2020, 1, 1)
        assert w.is_end == date(2021, 12, 31)
        assert w.oos_start == date(2022, 1, 1)
        assert w.oos_end == date(2022, 12, 31)

    def test_degradation_ratio_none_when_no_results(self):
        w = WalkForwardWindow(
            window_id=1,
            is_start=date(2020, 1, 1),
            is_end=date(2021, 12, 31),
            oos_start=date(2022, 1, 1),
            oos_end=date(2022, 12, 31),
        )
        assert w.degradation_ratio is None

    def test_degradation_ratio_none_when_only_is_result(self):
        w = make_window(oos_exp=None)
        assert w.degradation_ratio is None

    def test_degradation_ratio_none_when_only_oos_result(self):
        w = make_window(is_exp=None)
        assert w.degradation_ratio is None

    def test_degradation_ratio_computed_correctly(self):
        w = make_window(is_exp=0.5, oos_exp=0.4)
        assert w.degradation_ratio == pytest.approx(0.8)  # 0.4 / 0.5

    def test_degradation_ratio_none_when_is_exp_zero(self):
        w = make_window(is_exp=0.0, oos_exp=0.3)
        assert w.degradation_ratio is None

    def test_degradation_ratio_above_one_means_improvement(self):
        w = make_window(is_exp=0.4, oos_exp=0.5)
        assert w.degradation_ratio == pytest.approx(1.25)


# ===========================================================================
# WalkForwardResult Tests
# ===========================================================================


class TestWalkForwardResult:

    def test_empty_result(self):
        result = WalkForwardResult()
        assert result.windows == []
        assert result.avg_degradation_ratio is None
        assert result.avg_oos_expectancy is None
        assert result.all_oos_profitable is True  # vacuously true

    def test_avg_degradation_single_window(self):
        result = WalkForwardResult(windows=[make_window(is_exp=0.5, oos_exp=0.4)])
        assert result.avg_degradation_ratio == pytest.approx(0.8)

    def test_avg_degradation_multiple_windows(self):
        windows = [
            make_window(window_id=1, is_exp=1.0, oos_exp=0.8),   # ratio=0.8
            make_window(window_id=2, is_exp=1.0, oos_exp=0.6),   # ratio=0.6
        ]
        result = WalkForwardResult(windows=windows)
        assert result.avg_degradation_ratio == pytest.approx(0.7)

    def test_avg_degradation_ignores_none_ratios(self):
        windows = [
            make_window(window_id=1, is_exp=1.0, oos_exp=0.8),  # ratio=0.8
            make_window(window_id=2, is_exp=0.0, oos_exp=0.5),  # ratio=None (is=0)
        ]
        result = WalkForwardResult(windows=windows)
        assert result.avg_degradation_ratio == pytest.approx(0.8)  # ignores None

    def test_avg_oos_expectancy(self):
        windows = [
            make_window(window_id=1, oos_exp=0.4),
            make_window(window_id=2, oos_exp=0.6),
        ]
        result = WalkForwardResult(windows=windows)
        assert result.avg_oos_expectancy == pytest.approx(0.5)

    def test_avg_oos_expectancy_none_when_no_results(self):
        result = WalkForwardResult(windows=[make_window(is_exp=0.5, oos_exp=None)])
        assert result.avg_oos_expectancy is None

    def test_all_oos_profitable_true(self):
        windows = [
            make_window(window_id=1, oos_exp=0.3),
            make_window(window_id=2, oos_exp=0.5),
        ]
        result = WalkForwardResult(windows=windows)
        assert result.all_oos_profitable is True

    def test_all_oos_profitable_false_when_one_negative(self):
        windows = [
            make_window(window_id=1, oos_exp=0.3),
            make_window(window_id=2, oos_exp=-0.2),
        ]
        result = WalkForwardResult(windows=windows)
        assert result.all_oos_profitable is False

    def test_all_oos_profitable_false_when_oos_result_missing(self):
        result = WalkForwardResult(windows=[make_window(is_exp=0.5, oos_exp=None)])
        assert result.all_oos_profitable is False

    def test_summary_dataframe_columns(self):
        result = WalkForwardResult(windows=[make_window()])
        df = result.summary_dataframe()
        assert isinstance(df, pd.DataFrame)
        assert "window" in df.columns
        assert "is_start" in df.columns
        assert "oos_start" in df.columns
        assert "is_expectancy_r" in df.columns
        assert "oos_expectancy_r" in df.columns
        assert "degradation_ratio" in df.columns

    def test_summary_dataframe_row_count(self):
        windows = [make_window(window_id=i) for i in range(1, 4)]
        result = WalkForwardResult(windows=windows)
        df = result.summary_dataframe()
        assert len(df) == 3

    def test_summary_dataframe_no_results(self):
        w = WalkForwardWindow(
            window_id=1,
            is_start=date(2020, 1, 1),
            is_end=date(2021, 12, 31),
            oos_start=date(2022, 1, 1),
            oos_end=date(2022, 12, 31),
        )
        result = WalkForwardResult(windows=[w])
        df = result.summary_dataframe()
        assert len(df) == 1
        assert "is_expectancy_r" not in df.columns or pd.isna(df["is_expectancy_r"].iloc[0])


# ===========================================================================
# WalkForwardTester._generate_windows Tests
# ===========================================================================


class TestGenerateWindows:

    def make_tester(self, is_days=365, oos_days=182, step_days=182):
        config = BacktestConfig(
            walk_forward=WalkForwardConfig(
                is_window_days=is_days,
                oos_window_days=oos_days,
                step_days=step_days,
            )
        )
        return WalkForwardTester(
            strategies=[MagicMock()],
            risk_config=RiskConfig(),
            backtest_config=config,
        )

    def test_generates_windows_for_two_year_range(self):
        tester = self.make_tester(is_days=365, oos_days=182, step_days=365)
        start = date(2020, 1, 1)
        end = date(2022, 12, 31)
        windows = tester._generate_windows(
            tester._backtest_config.walk_forward, start, end
        )
        assert len(windows) >= 1

    def test_window_ids_are_sequential(self):
        tester = self.make_tester(is_days=365, oos_days=182, step_days=365)
        windows = tester._generate_windows(
            tester._backtest_config.walk_forward,
            date(2020, 1, 1),
            date(2023, 12, 31),
        )
        ids = [w.window_id for w in windows]
        assert ids == list(range(1, len(windows) + 1))

    def test_oos_starts_after_is_ends(self):
        tester = self.make_tester(is_days=365, oos_days=182, step_days=182)
        windows = tester._generate_windows(
            tester._backtest_config.walk_forward,
            date(2020, 1, 1),
            date(2023, 12, 31),
        )
        for w in windows:
            assert w.oos_start == w.is_end + timedelta(days=1)

    def test_no_window_exceeds_end_date(self):
        tester = self.make_tester(is_days=365, oos_days=182, step_days=182)
        end = date(2022, 12, 31)
        windows = tester._generate_windows(
            tester._backtest_config.walk_forward,
            date(2020, 1, 1),
            end,
        )
        for w in windows:
            assert w.oos_end <= end

    def test_empty_range_too_short_for_one_window(self):
        tester = self.make_tester(is_days=365, oos_days=365, step_days=365)
        windows = tester._generate_windows(
            tester._backtest_config.walk_forward,
            date(2020, 1, 1),
            date(2020, 6, 30),  # Only 6 months, can't fit IS(1yr) + OOS(1yr)
        )
        assert windows == []

    def test_windows_advance_by_step_days(self):
        step = 182
        tester = self.make_tester(is_days=365, oos_days=182, step_days=step)
        windows = tester._generate_windows(
            tester._backtest_config.walk_forward,
            date(2020, 1, 1),
            date(2023, 12, 31),
        )
        if len(windows) >= 2:
            diff = (windows[1].is_start - windows[0].is_start).days
            assert diff == step


# ===========================================================================
# WalkForwardTester.run Tests
# ===========================================================================


class TestWalkForwardTesterRun:

    def test_run_returns_walk_forward_result(
        self, mock_strategy, basic_risk_config, basic_backtest_config
    ):
        tester = WalkForwardTester(
            strategies=[mock_strategy],
            risk_config=basic_risk_config,
            backtest_config=basic_backtest_config,
        )

        mock_result = make_mock_result()

        with patch.object(tester, "_create_engine") as mock_create_engine:
            mock_engine = MagicMock()
            mock_engine.run.return_value = mock_result
            mock_create_engine.return_value = mock_engine

            data: dict = {}
            result = tester.run(data, date(2020, 1, 1), date(2022, 12, 31))

        assert isinstance(result, WalkForwardResult)
        assert len(result.windows) >= 1

    def test_run_creates_fresh_engine_per_window(
        self, mock_strategy, basic_risk_config, basic_backtest_config
    ):
        tester = WalkForwardTester(
            strategies=[mock_strategy],
            risk_config=basic_risk_config,
            backtest_config=basic_backtest_config,
        )

        mock_result = make_mock_result()

        with patch.object(tester, "_create_engine") as mock_create_engine:
            mock_engine = MagicMock()
            mock_engine.run.return_value = mock_result
            mock_create_engine.return_value = mock_engine

            tester.run({}, date(2020, 1, 1), date(2022, 12, 31))

            # Two engines per window (IS + OOS)
            n_windows = len(tester._generate_windows(
                basic_backtest_config.walk_forward,
                date(2020, 1, 1),
                date(2022, 12, 31),
            ))
            assert mock_create_engine.call_count == n_windows * 2

    def test_run_populates_is_and_oos_results(
        self, mock_strategy, basic_risk_config, basic_backtest_config
    ):
        tester = WalkForwardTester(
            strategies=[mock_strategy],
            risk_config=basic_risk_config,
            backtest_config=basic_backtest_config,
        )

        mock_result = make_mock_result()

        with patch.object(tester, "_create_engine") as mock_create_engine:
            mock_engine = MagicMock()
            mock_engine.run.return_value = mock_result
            mock_create_engine.return_value = mock_engine

            result = tester.run({}, date(2020, 1, 1), date(2022, 12, 31))

        for w in result.windows:
            assert w.is_result is not None
            assert w.oos_result is not None

    def test_run_with_multiple_strategies(
        self, basic_risk_config, basic_backtest_config
    ):
        strategies = [MagicMock(), MagicMock()]
        tester = WalkForwardTester(
            strategies=strategies,
            risk_config=basic_risk_config,
            backtest_config=basic_backtest_config,
        )

        mock_result = make_mock_result()

        with patch.object(tester, "_create_engine") as mock_create_engine:
            mock_engine = MagicMock()
            mock_engine.run.return_value = mock_result
            mock_create_engine.return_value = mock_engine

            result = tester.run({}, date(2020, 1, 1), date(2022, 12, 31))

        assert isinstance(result, WalkForwardResult)

    def test_create_engine_returns_backtest_engine(
        self, mock_strategy, basic_risk_config, basic_backtest_config
    ):
        """_create_engine should return a fresh BacktestEngine each time."""
        from serenity.execution.backtest.engine import BacktestEngine

        tester = WalkForwardTester(
            strategies=[mock_strategy],
            risk_config=basic_risk_config,
            backtest_config=basic_backtest_config,
        )
        engine1 = tester._create_engine()
        engine2 = tester._create_engine()

        assert isinstance(engine1, BacktestEngine)
        assert isinstance(engine2, BacktestEngine)
        assert engine1 is not engine2  # fresh instance each time
