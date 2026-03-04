"""Four-state risk ladder for the Serenity trading system.

Replaces the binary kill switch + drawdown throttle with a graduated
state machine: Normal → Caution → Defensive → Kill Switch.

Design: .worklogs/design/14-risk-ladder.md
"""

from __future__ import annotations

import logging
from enum import Enum

from serenity.config.models import RiskLadderConfig
from serenity.core.models import Trade

logger = logging.getLogger(__name__)


class RiskState(Enum):
    """Four states of the risk ladder, ordered from least to most severe."""

    NORMAL = "normal"
    CAUTION = "caution"
    DEFENSIVE = "defensive"
    KILL_SWITCH = "kill_switch"


_STATE_ORDER = [
    RiskState.NORMAL,
    RiskState.CAUTION,
    RiskState.DEFENSIVE,
    RiskState.KILL_SWITCH,
]


class RiskLadder:
    """Four-state risk state machine.

    Portfolio drawdown and per-strategy loss streaks are OR triggers —
    whichever is more severe wins.  Recovery requires passing stricter
    thresholds than the trigger (hysteresis), preventing whipsawing.

    Kill Switch imposes a mandatory time-based cooldown before re-entry
    at Defensive level.

    Usage in the engine:
    - Call ``advance_day(portfolio_drawdown)`` once per trading day.
    - Call ``on_trade_closed(trade)`` when a trade completes.
    - Call ``get_scaling(strategy)`` in ``evaluate()`` to get (r_scale, heat_cap_r).
    - Call ``is_halted(strategy)`` to block new entries.
    """

    def __init__(self, config: RiskLadderConfig) -> None:
        self._config = config
        self._state: RiskState = RiskState.NORMAL
        self._consecutive_losses: dict[str, int] = {}
        self._cooldown_days_remaining: int = 0

    # ------------------------------------------------------------------
    # State updates (called by engine)
    # ------------------------------------------------------------------

    def on_trade_closed(self, trade: Trade) -> None:
        """Update per-strategy consecutive loss streak.

        A loss (r_multiple < 0) increments the streak; any win resets it.
        """
        strategy = trade.position.strategy
        if trade.r_multiple < 0:
            prev = self._consecutive_losses.get(strategy, 0)
            self._consecutive_losses[strategy] = prev + 1
        else:
            self._consecutive_losses[strategy] = 0

    def advance_day(self, portfolio_drawdown: float) -> None:
        """Advance the ladder by one trading day and re-evaluate state.

        Should be called once per trading day (after equity is updated).

        Args:
            portfolio_drawdown: Current portfolio DD as a fraction (0.0–1.0).
        """
        if self._cooldown_days_remaining > 0:
            self._cooldown_days_remaining -= 1
            if self._cooldown_days_remaining == 0:
                self._state = RiskState.DEFENSIVE
                logger.warning(
                    "Risk ladder: Kill Switch cooldown expired → restarting at DEFENSIVE"
                )
            return  # Do not re-evaluate state during cooldown

        new_state = self._evaluate_dd_state(portfolio_drawdown)
        if new_state != self._state:
            logger.warning(
                "Risk ladder: %s → %s (portfolio DD %.1f%%)",
                self._state.value,
                new_state.value,
                portfolio_drawdown * 100,
            )
            self._state = new_state
            if new_state == RiskState.KILL_SWITCH:
                self._cooldown_days_remaining = (
                    self._config.recovery.kill_switch_cooldown_days
                )

    # ------------------------------------------------------------------
    # Queries (called during signal evaluation)
    # ------------------------------------------------------------------

    def is_halted(self, strategy: str | None = None) -> bool:
        """True if no new entries are allowed (Kill Switch state)."""
        return self.get_effective_state(strategy) == RiskState.KILL_SWITCH

    def get_scaling(self, strategy: str | None = None) -> tuple[float, float]:
        """Return (r_scale, heat_cap_r) for the effective state.

        Args:
            strategy: Strategy name for per-strategy loss streak evaluation.
                      If None, only portfolio-level state is considered.

        Returns:
            Tuple of (r_scale multiplier, absolute heat cap in R units).
            Returns (0.0, 0.0) for Kill Switch state.
        """
        state = self.get_effective_state(strategy)
        cfg = self._config
        if state == RiskState.NORMAL:
            return cfg.normal.r_scale, cfg.normal.heat_cap_r
        if state == RiskState.CAUTION:
            return cfg.caution.r_scale, cfg.caution.heat_cap_r
        if state == RiskState.DEFENSIVE:
            return cfg.defensive.r_scale, cfg.defensive.heat_cap_r
        return 0.0, 0.0  # KILL_SWITCH

    def get_effective_state(self, strategy: str | None = None) -> RiskState:
        """Most conservative state between portfolio-level and per-strategy.

        During Kill Switch cooldown, always returns KILL_SWITCH.
        """
        if self._cooldown_days_remaining > 0:
            return RiskState.KILL_SWITCH

        portfolio_idx = _STATE_ORDER.index(self._state)

        if strategy is not None:
            streak = self._consecutive_losses.get(strategy, 0)
            strategy_state = self._state_from_streak(streak)
            strategy_idx = _STATE_ORDER.index(strategy_state)
            return _STATE_ORDER[max(portfolio_idx, strategy_idx)]

        return self._state

    @property
    def state(self) -> RiskState:
        """Current portfolio-level ladder state."""
        return self._state

    @property
    def cooldown_days_remaining(self) -> int:
        """Days left in Kill Switch cooldown (0 if not in cooldown)."""
        return self._cooldown_days_remaining

    def consecutive_losses(self, strategy: str) -> int:
        """Current consecutive loss count for a strategy."""
        return self._consecutive_losses.get(strategy, 0)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _evaluate_dd_state(self, dd: float) -> RiskState:
        """Evaluate portfolio ladder state from drawdown with recovery hysteresis.

        Downward transitions are immediate (any trigger fires).
        Upward recovery requires falling below stricter thresholds.
        """
        cfg = self._config

        # Kill Switch: highest priority, always triggers
        if dd >= cfg.kill_switch.dd_threshold:
            return RiskState.KILL_SWITCH

        # Defensive: triggers from Normal or Caution only
        if dd >= cfg.defensive.dd_threshold and self._state in (
            RiskState.NORMAL,
            RiskState.CAUTION,
        ):
            return RiskState.DEFENSIVE

        # Caution: triggers from Normal only
        if dd >= cfg.caution.dd_threshold and self._state == RiskState.NORMAL:
            return RiskState.CAUTION

        # Recovery: Defensive → Caution (DD below recovery threshold)
        if self._state == RiskState.DEFENSIVE:
            if dd < cfg.recovery.defensive_to_caution_dd:
                return RiskState.CAUTION
            return RiskState.DEFENSIVE

        # Recovery: Caution → Normal (DD below stricter recovery threshold)
        if self._state == RiskState.CAUTION:
            if dd < cfg.recovery.caution_to_normal_dd:
                return RiskState.NORMAL
            return RiskState.CAUTION

        return RiskState.NORMAL

    def _state_from_streak(self, streak: int) -> RiskState:
        """Map a per-strategy consecutive loss streak to a ladder state."""
        cfg = self._config
        if streak >= cfg.kill_switch.loss_streak:
            return RiskState.KILL_SWITCH
        if streak >= cfg.defensive.loss_streak:
            return RiskState.DEFENSIVE
        if streak >= cfg.caution.loss_streak:
            return RiskState.CAUTION
        return RiskState.NORMAL
