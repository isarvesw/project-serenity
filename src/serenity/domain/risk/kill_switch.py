"""Kill switch monitor for the Serenity trading system.

Kill switches are circuit breakers that halt trading when statistical
evidence suggests the strategy is broken or market conditions are
adverse beyond tolerance.

See: thesis/04_RISK_MANAGEMENT.md
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from serenity.config.models import KillSwitchesConfig
from serenity.core.models import Trade

logger = logging.getLogger(__name__)


@dataclass
class KillSwitchStatus:
    """Result of a kill switch evaluation."""

    triggered: bool = False
    reason: str = ""
    strategy: str | None = None


class KillSwitchMonitor:
    """Evaluates kill switch conditions against recent trade history.

    Three independent switches:
    1. Negative expectancy -- rolling mean R-multiple <= threshold.
    2. Max drawdown -- current drawdown exceeds configured limit.
    3. Low profit factor -- rolling profit factor < threshold.

    Any single switch triggering is sufficient to halt trading.
    """

    def __init__(self, config: KillSwitchesConfig) -> None:
        self._config = config

    def check(
        self,
        trades: list[Trade],
        current_drawdown: float,
        peak_drawdown: float,
        strategy: str | None = None,
    ) -> KillSwitchStatus:
        """Check all kill switch conditions.

        Args:
            trades: Historical trades (most recent last).
            current_drawdown: Current drawdown as a fraction (0.0-1.0).
            peak_drawdown: Historical peak drawdown (unused in Phase 1;
                reserved for future adaptive thresholds).
            strategy: If provided, filter trades to this strategy only.

        Returns:
            KillSwitchStatus indicating whether any switch triggered.
        """
        # Filter trades by strategy if specified.
        filtered = trades
        if strategy is not None:
            filtered = [t for t in trades if t.position.strategy == strategy]

        # 1. Negative expectancy check.
        status = self._check_negative_expectancy(filtered, strategy)
        if status.triggered:
            return status

        # 2. Max drawdown check.
        status = self._check_max_drawdown(current_drawdown, strategy)
        if status.triggered:
            return status

        # 3. Low profit factor check.
        status = self._check_low_profit_factor(filtered, strategy)
        if status.triggered:
            return status

        return KillSwitchStatus(triggered=False)

    def _check_negative_expectancy(
        self,
        trades: list[Trade],
        strategy: str | None,
    ) -> KillSwitchStatus:
        """Check if rolling mean R-multiple is below threshold."""
        cfg = self._config.negative_expectancy
        n = cfg.rolling_trades

        if len(trades) < n:
            return KillSwitchStatus(triggered=False)

        recent = trades[-n:]
        mean_r = sum(t.r_multiple for t in recent) / n

        if mean_r <= cfg.threshold_r:
            reason = (
                f"Negative expectancy: mean R-multiple of last "
                f"{n} trades is {mean_r:.3f} "
                f"(<= threshold {cfg.threshold_r})"
            )
            logger.warning("Kill switch TRIGGERED [%s]: %s", strategy or "all", reason)
            return KillSwitchStatus(triggered=True, reason=reason, strategy=strategy)

        logger.debug(
            "Kill switch check [neg_expectancy]: mean_R=%.3f over %d trades (threshold %.2f) — OK",
            mean_r, n, cfg.threshold_r,
        )
        return KillSwitchStatus(triggered=False)

    def _check_max_drawdown(
        self,
        current_drawdown: float,
        strategy: str | None,
    ) -> KillSwitchStatus:
        """Check if current drawdown exceeds configured maximum.

        The threshold is: multiplier * baseline (10%).
        For the default multiplier of 1.5, this triggers at 15% drawdown.
        """
        cfg = self._config.max_drawdown
        baseline = 0.10  # 10% baseline drawdown reference
        threshold = cfg.multiplier * baseline

        if current_drawdown > threshold:
            reason = (
                f"Max drawdown exceeded: current {current_drawdown:.1%} "
                f"> threshold {threshold:.1%} "
                f"(multiplier={cfg.multiplier} x baseline={baseline:.0%})"
            )
            logger.warning("Kill switch TRIGGERED [%s]: %s", strategy or "all", reason)
            return KillSwitchStatus(triggered=True, reason=reason, strategy=strategy)
        return KillSwitchStatus(triggered=False)

    def _check_low_profit_factor(
        self,
        trades: list[Trade],
        strategy: str | None,
    ) -> KillSwitchStatus:
        """Check if rolling profit factor is below threshold.

        Profit factor = gross_profit / abs(gross_loss).
        If there are no losing trades, profit factor is infinite (no trigger).
        If there are no winning trades, profit factor is 0 (triggers).
        """
        cfg = self._config.low_profit_factor
        n = cfg.rolling_trades

        if len(trades) < n:
            return KillSwitchStatus(triggered=False)

        recent = trades[-n:]
        gross_profit = sum(t.pnl for t in recent if t.pnl > 0)
        gross_loss = sum(t.pnl for t in recent if t.pnl < 0)

        if gross_loss == 0:
            # No losses -- profit factor is effectively infinite.
            return KillSwitchStatus(triggered=False)

        profit_factor = gross_profit / abs(gross_loss)

        if profit_factor < cfg.threshold:
            reason = (
                f"Low profit factor: {profit_factor:.2f} over last "
                f"{n} trades (< threshold {cfg.threshold})"
            )
            logger.warning("Kill switch TRIGGERED [%s]: %s", strategy or "all", reason)
            return KillSwitchStatus(triggered=True, reason=reason, strategy=strategy)

        logger.debug(
            "Kill switch check [low_pf]: PF=%.2f over %d trades (threshold %.2f) — OK",
            profit_factor, n, cfg.threshold,
        )
        return KillSwitchStatus(triggered=False)
