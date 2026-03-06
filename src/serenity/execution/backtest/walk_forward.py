"""Walk-forward testing framework with IS/OOS analysis."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd

from serenity.execution.backtest.engine import BacktestEngine, BacktestResult
from serenity.execution.backtest.simulator import FillSimulator
from serenity.config.models import BacktestConfig, RiskConfig, WalkForwardConfig
from serenity.domain import RiskEngine
from serenity.domain import Strategy

logger = logging.getLogger(__name__)


@dataclass
class WalkForwardWindow:
    """A single IS/OOS window pair."""

    window_id: int
    is_start: date
    is_end: date
    oos_start: date
    oos_end: date
    is_result: BacktestResult | None = None
    oos_result: BacktestResult | None = None

    @property
    def degradation_ratio(self) -> float | None:
        """OOS expectancy / IS expectancy. < 1.0 means degradation."""
        if self.is_result is None or self.oos_result is None:
            return None
        is_exp = self.is_result.metrics.expectancy_r
        oos_exp = self.oos_result.metrics.expectancy_r
        if is_exp == 0:
            return None
        return oos_exp / is_exp


@dataclass
class WalkForwardResult:
    """Complete walk-forward test results."""

    windows: list[WalkForwardWindow] = field(default_factory=list)

    @property
    def avg_degradation_ratio(self) -> float | None:
        """Average degradation ratio across all windows."""
        ratios = [w.degradation_ratio for w in self.windows if w.degradation_ratio is not None]
        if not ratios:
            return None
        return sum(ratios) / len(ratios)

    @property
    def avg_oos_expectancy(self) -> float | None:
        """Average OOS expectancy R across windows."""
        exps = [
            w.oos_result.metrics.expectancy_r
            for w in self.windows
            if w.oos_result is not None
        ]
        if not exps:
            return None
        return sum(exps) / len(exps)

    @property
    def all_oos_profitable(self) -> bool:
        """Whether all OOS windows were profitable."""
        return all(
            w.oos_result is not None and w.oos_result.metrics.expectancy_r > 0
            for w in self.windows
        )

    def summary_dataframe(self) -> pd.DataFrame:
        """Build a summary DataFrame of all windows."""
        records = []
        for w in self.windows:
            row = {
                "window": w.window_id,
                "is_start": w.is_start,
                "is_end": w.is_end,
                "oos_start": w.oos_start,
                "oos_end": w.oos_end,
            }
            if w.is_result:
                row["is_trades"] = w.is_result.metrics.total_trades
                row["is_expectancy_r"] = w.is_result.metrics.expectancy_r
                row["is_win_rate"] = w.is_result.metrics.win_rate
                row["is_profit_factor"] = w.is_result.metrics.profit_factor
            if w.oos_result:
                row["oos_trades"] = w.oos_result.metrics.total_trades
                row["oos_expectancy_r"] = w.oos_result.metrics.expectancy_r
                row["oos_win_rate"] = w.oos_result.metrics.win_rate
                row["oos_profit_factor"] = w.oos_result.metrics.profit_factor
            row["degradation_ratio"] = w.degradation_ratio
            records.append(row)
        return pd.DataFrame(records)


class WalkForwardTester:
    """Runs walk-forward analysis with rolling IS/OOS windows."""

    def __init__(
        self,
        strategies: list[Strategy],
        risk_config: RiskConfig,
        backtest_config: BacktestConfig,
        initial_equity: float = 10000.0,
    ):
        self._strategies = strategies
        self._risk_config = risk_config
        self._backtest_config = backtest_config
        self._initial_equity = initial_equity

    def run(
        self,
        data: dict[str, pd.DataFrame],
        start_date: date,
        end_date: date,
        spy_data: pd.DataFrame | None = None,
        vix_data: pd.DataFrame | None = None,
    ) -> WalkForwardResult:
        """Run walk-forward testing across the full date range."""
        wf_config = self._backtest_config.walk_forward
        windows = self._generate_windows(wf_config, start_date, end_date)

        logger.info(f"Walk-forward: {len(windows)} windows from {start_date} to {end_date}")

        result = WalkForwardResult()

        for window in windows:
            logger.info(
                f"Window {window.window_id}: IS {window.is_start}-{window.is_end}, "
                f"OOS {window.oos_start}-{window.oos_end}"
            )

            # Run IS backtest
            is_engine = self._create_engine()
            window.is_result = is_engine.run(data, window.is_start, window.is_end, spy_data=spy_data, vix_data=vix_data)

            # Run OOS backtest
            oos_engine = self._create_engine()
            window.oos_result = oos_engine.run(data, window.oos_start, window.oos_end, spy_data=spy_data, vix_data=vix_data)

            logger.info(
                f"  IS: {window.is_result.metrics.total_trades} trades, "
                f"expectancy={window.is_result.metrics.expectancy_r:.4f}R | "
                f"OOS: {window.oos_result.metrics.total_trades} trades, "
                f"expectancy={window.oos_result.metrics.expectancy_r:.4f}R | "
                f"degradation={window.degradation_ratio}"
            )

            result.windows.append(window)

        logger.info(
            f"Walk-forward complete: avg degradation={result.avg_degradation_ratio}, "
            f"avg OOS expectancy={result.avg_oos_expectancy}R"
        )
        return result

    def _generate_windows(
        self, config: WalkForwardConfig, start_date: date, end_date: date
    ) -> list[WalkForwardWindow]:
        """Generate IS/OOS window pairs."""
        windows: list[WalkForwardWindow] = []
        window_id = 1
        current_start = start_date

        while True:
            is_start = current_start
            is_end = is_start + timedelta(days=config.is_window_days)
            oos_start = is_end + timedelta(days=1)
            oos_end = oos_start + timedelta(days=config.oos_window_days)

            if oos_start > end_date:
                break

            # Clip OOS end to the data range boundary if it extends slightly past
            oos_end = min(oos_end, end_date)

            windows.append(
                WalkForwardWindow(
                    window_id=window_id,
                    is_start=is_start,
                    is_end=is_end,
                    oos_start=oos_start,
                    oos_end=oos_end,
                )
            )

            window_id += 1
            current_start += timedelta(days=config.step_days)

        return windows

    def _create_engine(self) -> BacktestEngine:
        """Create a fresh backtest engine for each window."""
        risk_engine = RiskEngine(self._risk_config, self._initial_equity)
        fill_simulator = FillSimulator(
            self._backtest_config.slippage,
            self._backtest_config.commissions,
        )
        return BacktestEngine(
            strategies=self._strategies,
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=self._initial_equity,
        )
