"""Core risk engine for the Serenity trading system.

Implements the risk evaluation pipeline that every signal must pass
before an order can be placed:

1. Risk ladder halt check (Kill Switch state)
2. Risk ladder scaling (R% and heat cap from current ladder state)
2b. Regime modifier (optional — scales R and heat cap by market regime)
3. Volatility adjustment (VIX-based heat cap reduction)
4. Cluster limits (per-strategy, per-sector, per-direction)
5. Portfolio heat cap
6. Position sizing

See: thesis/04_RISK_MANAGEMENT.md
Design: .worklogs/design/12-regime-as-risk-modifier.md
        .worklogs/design/14-risk-ladder.md
"""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass

import numpy as np

from serenity.config.models import RegimeAdjustmentEntry, RiskConfig
from serenity.core.models import Position, Signal, Trade
from serenity.domain.market.regime import MarketRegime
from serenity.domain.risk.exposure import ExposureTracker
from serenity.domain.risk.position_sizer import PositionSizer, SizingResult
from serenity.domain.risk.risk_ladder import RiskLadder

logger = logging.getLogger(__name__)


@dataclass
class RiskDecision:
    """Result of the risk evaluation pipeline."""

    approved: bool
    shares: int = 0
    risk_amount: float = 0.0
    rejection_reason: str = ""


class RiskEngine:
    """Central risk engine enforcing all risk doctrine rules.

    Every trade signal must pass through ``evaluate()`` before an order
    can be created.  The engine is stateful: it tracks current equity,
    peak equity (for drawdown), open positions (for heat/cluster), and
    the risk ladder state (drawdown and loss streaks).
    """

    def __init__(self, config: RiskConfig, initial_equity: float) -> None:
        self._config = config
        self._equity = initial_equity
        self._peak_equity = initial_equity
        self._sizer = PositionSizer()
        self._exposure = ExposureTracker()
        self._risk_ladder = RiskLadder(config.risk_ladder)
        # VIX rolling window for volatility adjustment (252-day trailing)
        self._vix_window: deque[float] = deque(maxlen=252)
        self._current_vix: float | None = None
        # Regime state (updated daily when SPY data + regime_adjustment config present)
        self._current_regime: MarketRegime | None = None
        self._new_entries_today: int = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def evaluate(self, signal: Signal) -> RiskDecision:
        """Run the risk evaluation pipeline.

        Args:
            signal: The trading signal to evaluate.

        Returns:
            RiskDecision indicating approval or rejection with reason.
        """
        # Step 1: Risk ladder — halt check (Kill Switch state).
        if self._risk_ladder.is_halted(signal.strategy):
            state = self._risk_ladder.get_effective_state(signal.strategy)
            reason = f"Risk ladder halted: state={state.value}"
            logger.warning("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        # Step 2: Risk ladder — get scaled R% and heat cap.
        r_scale, effective_heat_cap = self._risk_ladder.get_scaling(signal.strategy)
        effective_r = self._config.r_percent * r_scale

        # Step 2b: Regime modifier — optional multiplicative scaling.
        regime_adj = self._get_regime_adjustment()
        if regime_adj is not None:
            effective_r *= regime_adj.r_scale
            effective_heat_cap *= regime_adj.heat_cap_scale
            logger.debug(
                "Regime %s: r_scale=%.2f heat_cap_scale=%.2f → effective_r=%.4f heat_cap=%.2fR",
                self._current_regime.value if self._current_regime else "N/A",
                regime_adj.r_scale,
                regime_adj.heat_cap_scale,
                effective_r,
                effective_heat_cap,
            )
            # Check max new entries per day for this regime.
            if regime_adj.max_new_entries is not None:
                if self._new_entries_today >= regime_adj.max_new_entries:
                    reason = (
                        f"Regime entry limit: {self._new_entries_today}/"
                        f"{regime_adj.max_new_entries} entries today "
                        f"({self._current_regime.value if self._current_regime else 'unknown'} regime)"
                    )
                    logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
                    return RiskDecision(approved=False, rejection_reason=reason)

        # Step 3: Volatility adjustment — reduce heat cap when VIX is elevated.
        vol_cfg = self._config.volatility_adjustment
        if (
            vol_cfg.enabled
            and self._current_vix is not None
            and len(self._vix_window) >= 63  # min 1 quarter for a meaningful percentile
        ):
            vix_threshold = float(np.percentile(list(self._vix_window), vol_cfg.vix_percentile_threshold))
            if self._current_vix > vix_threshold:
                effective_heat_cap = max(0.0, effective_heat_cap - vol_cfg.heat_reduction_r)
                logger.debug(
                    "VIX adjustment: %.1f > %.0fth pct (%.1f) → heat cap reduced by %.1fR to %.1fR",
                    self._current_vix, vol_cfg.vix_percentile_threshold, vix_threshold,
                    vol_cfg.heat_reduction_r, effective_heat_cap,
                )

        # Step 4: Cluster limits.
        exposure_state = self._exposure.get_state(self._equity)
        cluster = self._config.cluster_limits

        strategy_count = exposure_state.positions_by_strategy.get(signal.strategy, 0)
        if strategy_count >= cluster.max_per_strategy:
            reason = (
                f"Cluster limit: strategy '{signal.strategy}' already has "
                f"{strategy_count} positions (max {cluster.max_per_strategy})"
            )
            logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        direction_key = signal.direction.value
        direction_count = exposure_state.positions_by_direction.get(direction_key, 0)
        if direction_count >= cluster.max_same_direction:
            reason = (
                f"Cluster limit: direction '{direction_key}' already has "
                f"{direction_count} positions (max {cluster.max_same_direction})"
            )
            logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        # Sector check -- signal metadata may contain 'sector'.
        sector = signal.metadata.get("sector", "UNKNOWN") if signal.metadata else "UNKNOWN"
        if sector != "UNKNOWN":
            sector_count = exposure_state.positions_by_sector.get(sector, 0)
            if sector_count >= cluster.max_per_sector:
                reason = (
                    f"Cluster limit: sector '{sector}' already has "
                    f"{sector_count} positions (max {cluster.max_per_sector})"
                )
                logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
                return RiskDecision(approved=False, rejection_reason=reason)

        # Step 5: Portfolio heat cap.
        if exposure_state.total_heat_r >= effective_heat_cap:
            reason = (
                f"Heat cap exceeded: current heat {exposure_state.total_heat_r:.2f}R "
                f">= cap {effective_heat_cap:.2f}R"
            )
            logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        # Step 6: Position sizing.
        try:
            sizing: SizingResult = self._sizer.calculate(
                equity=self._equity,
                r_percent=effective_r,
                entry_price=signal.entry_price,
                stop_price=signal.stop_price,
            )
        except ValueError as exc:
            reason = f"Sizing error: {exc}"
            logger.warning("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        if sizing.shares <= 0:
            reason = "Position size computed to 0 shares"
            logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        # Additional heat check: would this new position exceed heat cap?
        new_risk_r = (sizing.risk_amount / self._equity * 100) if self._equity > 0 else 0.0
        if exposure_state.total_heat_r + new_risk_r > effective_heat_cap:
            reason = (
                f"Heat cap would be exceeded: current {exposure_state.total_heat_r:.2f}R "
                f"+ new {new_risk_r:.2f}R > cap {effective_heat_cap:.2f}R"
            )
            logger.info("Risk REJECTED [%s %s]: %s", signal.strategy, signal.symbol, reason)
            return RiskDecision(approved=False, rejection_reason=reason)

        logger.info(
            "Risk APPROVED [%s %s]: %d shares, risk $%.2f (%.2fR), "
            "heat %.2fR -> %.2fR / %.2fR cap",
            signal.strategy,
            signal.symbol,
            sizing.shares,
            sizing.risk_amount,
            new_risk_r,
            exposure_state.total_heat_r,
            exposure_state.total_heat_r + new_risk_r,
            effective_heat_cap,
        )

        # Approved — track daily entry count for regime limits.
        self._new_entries_today += 1

        return RiskDecision(
            approved=True,
            shares=sizing.shares,
            risk_amount=sizing.risk_amount,
        )

    def update_regime(self, regime: MarketRegime) -> None:
        """Update current market regime and reset daily entry counter.

        Called once per trading day (at start of day) by the backtest engine
        when SPY data is available and regime_adjustment is configured.
        Resets the daily new-entry counter used for regime max_new_entries limits.

        Args:
            regime: Detected market regime for the current day.
        """
        if regime != self._current_regime:
            logger.info(
                "Regime: %s → %s",
                self._current_regime.value if self._current_regime else "none",
                regime.value,
            )
        self._current_regime = regime
        self._new_entries_today = 0

    def update_vix(self, vix: float) -> None:
        """Record today's VIX close for volatility adjustment.

        Called once per trading day by the backtest engine before evaluating
        signals.  Maintains a 252-day rolling window used to compute the
        percentile threshold in Step 3.

        Args:
            vix: VIX closing value for the current day.
        """
        self._current_vix = vix
        self._vix_window.append(vix)

    def update_equity(self, equity: float) -> None:
        """Update current equity and advance the risk ladder by one trading day.

        Called once per trading day by the backtest engine.

        Args:
            equity: New equity value.
        """
        self._equity = equity
        if equity > self._peak_equity:
            self._peak_equity = equity
        self._risk_ladder.advance_day(self.current_drawdown)

    def record_trade(self, trade: Trade) -> None:
        """Record a completed trade for risk ladder evaluation.

        Args:
            trade: The completed trade.
        """
        self._risk_ladder.on_trade_closed(trade)

    def update_positions(self, positions: list[Position]) -> None:
        """Replace the full list of open positions in the exposure tracker.

        Args:
            positions: All currently open positions.
        """
        self._exposure.update(positions)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def current_drawdown(self) -> float:
        """Current drawdown as a fraction (0.0 to 1.0)."""
        if self._peak_equity <= 0:
            return 0.0
        return max(0.0, (self._peak_equity - self._equity) / self._peak_equity)

    @property
    def equity(self) -> float:
        """Current equity."""
        return self._equity

    @property
    def peak_equity(self) -> float:
        """Peak equity (high-water mark)."""
        return self._peak_equity

    @property
    def current_regime(self) -> MarketRegime | None:
        """Current market regime (None if not set)."""
        return self._current_regime

    @property
    def risk_ladder(self) -> RiskLadder:
        """Expose the risk ladder for inspection and testing."""
        return self._risk_ladder

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _get_regime_adjustment(self) -> RegimeAdjustmentEntry | None:
        """Return the regime adjustment entry for the current regime.

        Returns None if regime adjustment is not configured or regime is unknown.
        """
        if self._config.regime_adjustment is None or self._current_regime is None:
            return None
        adj = self._config.regime_adjustment
        if self._current_regime == MarketRegime.BULL:
            return adj.bull
        if self._current_regime == MarketRegime.CHOPPY_BULL:
            return adj.choppy_bull if adj.choppy_bull is not None else adj.neutral
        if self._current_regime == MarketRegime.WEAK_BULL:
            return adj.weak_bull if adj.weak_bull is not None else adj.neutral
        if self._current_regime == MarketRegime.NEUTRAL:
            return adj.neutral
        return adj.bear
