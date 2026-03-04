"""Tests for the RiskEngine - the capital protection gatekeeper."""

import pytest
from datetime import date
from serenity.config.models import (
    RiskConfig,
    ClusterLimits,
    RiskLadderConfig,
    RiskLadderStateConfig,
    RiskLadderKillSwitchConfig,
    RiskLadderRecoveryConfig,
)
from serenity.core.enums import Direction, ExitReason, PositionStatus
from serenity.core.models import Position, Signal, Trade
from serenity.domain import RiskEngine
from serenity.domain.risk.risk_ladder import RiskLadder, RiskState


@pytest.fixture
def default_risk_config():
    """Standard risk configuration for testing."""
    return RiskConfig(
        r_percent=0.01,  # 1% per trade
        cluster_limits=ClusterLimits(
            max_per_strategy=3,
            max_per_sector=3,
            max_same_direction=4,
        ),
        risk_ladder=RiskLadderConfig(
            normal=RiskLadderStateConfig(dd_threshold=0.08, loss_streak=0, r_scale=1.0, heat_cap_r=5.0),
            caution=RiskLadderStateConfig(dd_threshold=0.08, loss_streak=6, r_scale=0.75, heat_cap_r=4.0),
            defensive=RiskLadderStateConfig(dd_threshold=0.14, loss_streak=8, r_scale=0.5, heat_cap_r=3.0),
            kill_switch=RiskLadderKillSwitchConfig(dd_threshold=0.20, loss_streak=10),
            recovery=RiskLadderRecoveryConfig(
                kill_switch_cooldown_days=10,
                defensive_to_caution_dd=0.14,
                caution_to_normal_dd=0.05,
            ),
        ),
    )


@pytest.fixture
def sample_signal():
    """Create a sample trading signal for testing."""
    return Signal(
        strategy="test_strategy",
        symbol="AAPL",
        direction=Direction.LONG,
        entry_price=150.0,
        stop_price=145.0,  # $5 risk per share
        target_price=162.5,
        timestamp=date(2023, 6, 15),
        strength=0.75,
        metadata={"sector": "Technology"},
    )


def create_trade(pnl: float, r_multiple: float, strategy: str = "test_strategy") -> Trade:
    """Helper to create a trade with specific PnL and R-multiple."""
    position = Position(
        position_id="test123",
        strategy=strategy,
        symbol="AAPL",
        direction=Direction.LONG,
        entry_date=date(2023, 1, 1),
        entry_price=100.0,
        shares=10,
        stop_price=95.0,
        target_price=110.0,
        risk_amount=50.0,
        status=PositionStatus.CLOSED,
    )
    return Trade(
        trade_id="trade123",
        position=position,
        exit_date=date(2023, 1, 10),
        exit_price=100.0 + (pnl / 10),
        exit_reason=ExitReason.TARGET_HIT if pnl > 0 else ExitReason.STOP_HIT,
        pnl=pnl,
        r_multiple=r_multiple,
        holding_days=9,
    )


# ============================================================================
# Position Sizing Tests
# ============================================================================


class TestPositionSizing:
    """Test the position sizing calculation (Step 6 of risk pipeline)."""

    def test_basic_sizing_1_percent_risk(self, default_risk_config, sample_signal):
        """Position sized to risk exactly 1% of equity."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        decision = engine.evaluate(sample_signal)

        assert decision.approved
        # $10,000 × 1% = $100 risk
        # $5 risk per share (150 - 145)
        # $100 / $5 = 20 shares
        assert decision.shares == 20
        assert decision.risk_amount == 100.0

    def test_sizing_with_different_equity(self, default_risk_config, sample_signal):
        """Position sizing scales with equity."""
        engine = RiskEngine(default_risk_config, initial_equity=50000.0)

        decision = engine.evaluate(sample_signal)

        assert decision.approved
        # $50,000 × 1% = $500 risk
        # $500 / $5 = 100 shares
        assert decision.shares == 100
        assert decision.risk_amount == 500.0

    def test_sizing_with_tight_stop(self, default_risk_config):
        """Tight stops result in more shares."""
        signal = Signal(
            strategy="test",
            symbol="AAPL",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=99.0,  # Only $1 risk per share
            target_price=105.0,
            timestamp=date(2023, 6, 15),
            strength=0.8,
        )
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        decision = engine.evaluate(signal)

        assert decision.approved
        # $100 / $1 = 100 shares
        assert decision.shares == 100

    def test_sizing_with_wide_stop(self, default_risk_config):
        """Wide stops result in fewer shares."""
        signal = Signal(
            strategy="test",
            symbol="AAPL",
            direction=Direction.LONG,
            entry_price=100.0,
            stop_price=90.0,  # $10 risk per share
            target_price=120.0,
            timestamp=date(2023, 6, 15),
            strength=0.8,
        )
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        decision = engine.evaluate(signal)

        assert decision.approved
        # $100 / $10 = 10 shares
        assert decision.shares == 10


# ============================================================================
# Heat Cap Tests
# ============================================================================


class TestHeatCap:
    """Test portfolio heat cap enforcement (Step 5 of risk pipeline)."""

    def test_reject_when_heat_cap_exceeded(self, default_risk_config, sample_signal):
        """Reject signal when adding it would exceed heat cap."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        positions = [
            Position(
                position_id="pos0",
                strategy="strat0",
                symbol="SYM0",
                direction=Direction.LONG,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=95.0,
                target_price=110.0,
                risk_amount=100.0,  # 1R
                status=PositionStatus.OPEN,
            ),
            Position(
                position_id="pos1",
                strategy="strat1",
                symbol="SYM1",
                direction=Direction.LONG,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=95.0,
                target_price=110.0,
                risk_amount=100.0,  # 1R
                status=PositionStatus.OPEN,
            ),
            Position(
                position_id="pos2",
                strategy="strat2",
                symbol="SYM2",
                direction=Direction.SHORT,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=105.0,
                target_price=90.0,
                risk_amount=100.0,  # 1R
                status=PositionStatus.OPEN,
            ),
            Position(
                position_id="pos3",
                strategy="strat3",
                symbol="SYM3",
                direction=Direction.SHORT,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=105.0,
                target_price=90.0,
                risk_amount=200.0,  # 2R
                status=PositionStatus.OPEN,
            ),
        ]
        engine.update_positions(positions)

        # 4R total heat. Try to add 1R more.
        decision1 = engine.evaluate(sample_signal)

        if decision1.approved:
            new_position = Position(
                position_id="new_pos",
                strategy=sample_signal.strategy,
                symbol=sample_signal.symbol,
                direction=sample_signal.direction,
                entry_date=date(2023, 6, 15),
                entry_price=sample_signal.entry_price,
                shares=decision1.shares,
                stop_price=sample_signal.stop_price,
                target_price=sample_signal.target_price,
                risk_amount=decision1.risk_amount,
                status=PositionStatus.OPEN,
            )
            engine.update_positions(positions + [new_position])

            signal2 = Signal(
                strategy="another_strat",
                symbol="MSFT",
                direction=Direction.SHORT,
                entry_price=300.0,
                stop_price=305.0,
                target_price=290.0,
                timestamp=date(2023, 6, 16),
                strength=0.7,
            )
            decision2 = engine.evaluate(signal2)

            assert not decision2.approved
            assert "heat" in decision2.rejection_reason.lower()
        else:
            assert not decision1.approved
            assert "heat" in decision1.rejection_reason.lower()

    def test_allow_when_under_heat_cap(self, default_risk_config, sample_signal):
        """Allow signal when heat is below cap."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        positions = [
            Position(
                position_id=f"pos{i}",
                strategy="test",
                symbol=f"SYM{i}",
                direction=Direction.LONG,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=95.0,
                target_price=110.0,
                risk_amount=100.0,
                status=PositionStatus.OPEN,
            )
            for i in range(3)
        ]
        engine.update_positions(positions)

        # 3R heat, cap is 5R — should allow
        decision = engine.evaluate(sample_signal)

        assert decision.approved


# ============================================================================
# Cluster Limits Tests
# ============================================================================


class TestClusterLimits:
    """Test cluster limit enforcement (Step 4 of risk pipeline)."""

    def test_max_per_strategy_limit(self, default_risk_config, sample_signal):
        """Reject when strategy already has max positions."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        positions = [
            Position(
                position_id=f"pos{i}",
                strategy="test_strategy",
                symbol=f"SYM{i}",
                direction=Direction.LONG,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=95.0,
                target_price=110.0,
                risk_amount=100.0,
                status=PositionStatus.OPEN,
            )
            for i in range(3)
        ]
        engine.update_positions(positions)

        decision = engine.evaluate(sample_signal)

        assert not decision.approved
        assert "Cluster limit: strategy" in decision.rejection_reason

    def test_max_same_direction_limit(self, default_risk_config, sample_signal):
        """Reject when too many positions in same direction."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        positions = [
            Position(
                position_id=f"pos{i}",
                strategy=f"strat{i}",
                symbol=f"SYM{i}",
                direction=Direction.LONG,
                entry_date=date(2023, 1, 1),
                entry_price=100.0,
                shares=10,
                stop_price=95.0,
                target_price=110.0,
                risk_amount=100.0,
                status=PositionStatus.OPEN,
            )
            for i in range(4)
        ]
        engine.update_positions(positions)

        decision = engine.evaluate(sample_signal)

        assert not decision.approved
        assert "Cluster limit: direction" in decision.rejection_reason
        assert "LONG" in decision.rejection_reason


# ============================================================================
# Risk Ladder Tests
# ============================================================================


class TestRiskLadder:
    """Test the four-state risk ladder state machine."""

    def _make_ladder(self, **recovery_kwargs) -> RiskLadder:
        """Create a RiskLadder with standard thresholds."""
        recovery = RiskLadderRecoveryConfig(
            kill_switch_cooldown_days=recovery_kwargs.get("cooldown", 10),
            defensive_to_caution_dd=0.14,
            caution_to_normal_dd=0.05,
        )
        cfg = RiskLadderConfig(
            normal=RiskLadderStateConfig(dd_threshold=0.08, loss_streak=0, r_scale=1.0, heat_cap_r=5.0),
            caution=RiskLadderStateConfig(dd_threshold=0.08, loss_streak=6, r_scale=0.75, heat_cap_r=4.0),
            defensive=RiskLadderStateConfig(dd_threshold=0.14, loss_streak=8, r_scale=0.5, heat_cap_r=3.0),
            kill_switch=RiskLadderKillSwitchConfig(dd_threshold=0.20, loss_streak=10),
            recovery=recovery,
        )
        return RiskLadder(cfg)

    def test_initial_state_is_normal(self):
        """Ladder starts in Normal state."""
        ladder = self._make_ladder()
        assert ladder.state == RiskState.NORMAL

    def test_normal_scaling(self):
        """Normal state: full R scale, 5R heat cap."""
        ladder = self._make_ladder()
        r_scale, heat_cap = ladder.get_scaling("test")
        assert r_scale == 1.0
        assert heat_cap == 5.0

    def test_dd_triggers_caution(self):
        """DD ≥ 8% triggers Caution from Normal."""
        ladder = self._make_ladder()
        ladder.advance_day(0.09)  # 9% DD
        assert ladder.state == RiskState.CAUTION

    def test_dd_triggers_defensive_from_normal(self):
        """DD ≥ 14% triggers Defensive directly from Normal."""
        ladder = self._make_ladder()
        ladder.advance_day(0.15)
        assert ladder.state == RiskState.DEFENSIVE

    def test_dd_triggers_defensive_from_caution(self):
        """DD ≥ 14% triggers Defensive from Caution."""
        ladder = self._make_ladder()
        ladder.advance_day(0.09)  # → Caution
        ladder.advance_day(0.15)  # → Defensive
        assert ladder.state == RiskState.DEFENSIVE

    def test_dd_triggers_kill_switch(self):
        """DD ≥ 20% triggers Kill Switch."""
        ladder = self._make_ladder()
        ladder.advance_day(0.21)
        assert ladder.state == RiskState.KILL_SWITCH
        assert ladder.is_halted()

    def test_caution_scaling(self):
        """Caution state: 0.75R scale, 4R heat cap."""
        ladder = self._make_ladder()
        ladder.advance_day(0.09)
        r_scale, heat_cap = ladder.get_scaling("test")
        assert r_scale == 0.75
        assert heat_cap == 4.0

    def test_defensive_scaling(self):
        """Defensive state: 0.5R scale, 3R heat cap."""
        ladder = self._make_ladder()
        ladder.advance_day(0.15)
        r_scale, heat_cap = ladder.get_scaling("test")
        assert r_scale == 0.5
        assert heat_cap == 3.0

    def test_kill_switch_scaling(self):
        """Kill Switch state: 0.0 scale (no new entries)."""
        ladder = self._make_ladder()
        ladder.advance_day(0.21)
        r_scale, heat_cap = ladder.get_scaling("test")
        assert r_scale == 0.0
        assert heat_cap == 0.0

    def test_caution_recovery_to_normal(self):
        """Caution recovers to Normal when DD < 5%."""
        ladder = self._make_ladder()
        ladder.advance_day(0.09)  # → Caution
        assert ladder.state == RiskState.CAUTION
        ladder.advance_day(0.04)  # DD < 5% → Normal
        assert ladder.state == RiskState.NORMAL

    def test_caution_no_recovery_at_6_percent(self):
        """Caution does NOT recover at 6% DD (must be < 5%)."""
        ladder = self._make_ladder()
        ladder.advance_day(0.09)
        assert ladder.state == RiskState.CAUTION
        ladder.advance_day(0.06)  # Still above 5% recovery threshold
        assert ladder.state == RiskState.CAUTION

    def test_defensive_recovery_to_caution(self):
        """Defensive recovers to Caution when DD < 14%."""
        ladder = self._make_ladder()
        ladder.advance_day(0.15)  # → Defensive
        assert ladder.state == RiskState.DEFENSIVE
        ladder.advance_day(0.12)  # DD < 14% → Caution
        assert ladder.state == RiskState.CAUTION

    def test_defensive_stays_above_recovery_threshold(self):
        """Defensive does not recover if DD ≥ 14%."""
        ladder = self._make_ladder()
        ladder.advance_day(0.15)  # → Defensive
        ladder.advance_day(0.14)  # Exactly at threshold, not below
        assert ladder.state == RiskState.DEFENSIVE

    def test_kill_switch_cooldown(self):
        """Kill Switch exits after cooldown and restarts at Defensive."""
        ladder = self._make_ladder(cooldown=3)
        ladder.advance_day(0.21)  # → Kill Switch, starts cooldown
        assert ladder.state == RiskState.KILL_SWITCH
        assert ladder.cooldown_days_remaining == 3

        ladder.advance_day(0.21)  # Day 1 of cooldown
        assert ladder.state == RiskState.KILL_SWITCH
        assert ladder.cooldown_days_remaining == 2

        ladder.advance_day(0.21)  # Day 2
        assert ladder.cooldown_days_remaining == 1

        ladder.advance_day(0.21)  # Day 3 — cooldown expires
        assert ladder.state == RiskState.DEFENSIVE
        assert ladder.cooldown_days_remaining == 0

    def test_no_dd_evaluation_during_cooldown(self):
        """DD does not change state during Kill Switch cooldown."""
        ladder = self._make_ladder(cooldown=3)
        ladder.advance_day(0.21)  # → Kill Switch
        assert ladder.state == RiskState.KILL_SWITCH

        # Even with DD back to normal, stays halted during cooldown
        ladder.advance_day(0.01)
        assert ladder.state == RiskState.KILL_SWITCH
        assert ladder.is_halted()

    def test_loss_streak_triggers_caution(self):
        """6 consecutive losses triggers Caution per-strategy."""
        ladder = self._make_ladder()
        strategy = "pullback_v1"
        for _ in range(6):
            ladder.on_trade_closed(create_trade(-50.0, -1.0, strategy))
        # Portfolio state is Normal, but strategy state should be Caution
        assert ladder.consecutive_losses(strategy) == 6
        assert ladder.get_effective_state(strategy) == RiskState.CAUTION

    def test_loss_streak_triggers_defensive(self):
        """8 consecutive losses triggers Defensive per-strategy."""
        ladder = self._make_ladder()
        strategy = "pullback_v1"
        for _ in range(8):
            ladder.on_trade_closed(create_trade(-50.0, -1.0, strategy))
        assert ladder.get_effective_state(strategy) == RiskState.DEFENSIVE

    def test_loss_streak_triggers_kill_switch(self):
        """10 consecutive losses triggers Kill Switch per-strategy."""
        ladder = self._make_ladder()
        strategy = "pullback_v1"
        for _ in range(10):
            ladder.on_trade_closed(create_trade(-50.0, -1.0, strategy))
        assert ladder.get_effective_state(strategy) == RiskState.KILL_SWITCH
        assert ladder.is_halted(strategy)

    def test_winning_trade_resets_streak(self):
        """A winning trade resets the loss streak."""
        ladder = self._make_ladder()
        strategy = "pullback_v1"
        for _ in range(7):
            ladder.on_trade_closed(create_trade(-50.0, -1.0, strategy))
        assert ladder.consecutive_losses(strategy) == 7

        ladder.on_trade_closed(create_trade(100.0, 2.0, strategy))
        assert ladder.consecutive_losses(strategy) == 0
        assert ladder.get_effective_state(strategy) == RiskState.NORMAL

    def test_other_strategy_not_affected_by_streak(self):
        """Loss streak in one strategy does not affect another."""
        ladder = self._make_ladder()
        for _ in range(10):
            ladder.on_trade_closed(create_trade(-50.0, -1.0, "bad_strategy"))

        assert ladder.get_effective_state("bad_strategy") == RiskState.KILL_SWITCH
        assert ladder.get_effective_state("good_strategy") == RiskState.NORMAL

    def test_portfolio_dd_and_streak_take_more_severe(self):
        """Portfolio DD in Caution + strategy in Normal = Caution for that strategy."""
        ladder = self._make_ladder()
        ladder.advance_day(0.09)  # Portfolio → Caution
        # Strategy with no losses should still see Caution (portfolio state wins)
        assert ladder.get_effective_state("clean_strategy") == RiskState.CAUTION

    def test_no_halt_in_normal(self):
        """Normal state does not halt trading."""
        ladder = self._make_ladder()
        assert not ladder.is_halted()
        assert not ladder.is_halted("test_strategy")


# ============================================================================
# Risk Ladder Engine Integration Tests
# ============================================================================


class TestRiskLadderInEngine:
    """Test risk ladder integration with the RiskEngine."""

    def test_caution_reduces_r(self, default_risk_config, sample_signal):
        """Caution state reduces R per trade."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)
        engine.update_equity(9100.0)  # 9% DD → Caution
        # update_equity triggers advance_day, which should move ladder to Caution

        decision = engine.evaluate(sample_signal)

        assert decision.approved
        # 0.75 r_scale × 1% = 0.75% of $9100 ≈ $68.25
        # $68.25 / $5 per share = 13 shares → $65 risk
        assert decision.risk_amount == pytest.approx(65.0, abs=5.0)

    def test_defensive_reduces_r_further(self, default_risk_config, sample_signal):
        """Defensive state reduces R to 0.5×."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)
        engine.update_equity(8500.0)  # 15% DD → Defensive

        decision = engine.evaluate(sample_signal)

        assert decision.approved
        # 0.5 r_scale × 1% = 0.5% of $8500 = $42.50
        # $42.50 / $5 = 8 shares → $40 risk
        assert decision.risk_amount == pytest.approx(40.0, abs=5.0)

    def test_kill_switch_halts_trading(self, default_risk_config, sample_signal):
        """Kill Switch state rejects all new entries."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)
        engine.update_equity(7900.0)  # 21% DD → Kill Switch

        decision = engine.evaluate(sample_signal)

        assert not decision.approved
        assert "kill_switch" in decision.rejection_reason.lower()

    def test_loss_streak_halts_strategy(self, default_risk_config, sample_signal):
        """10 consecutive losses halts that strategy via per-strategy Kill Switch."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        for _ in range(10):
            engine.record_trade(create_trade(-50.0, -1.0, "test_strategy"))

        decision = engine.evaluate(sample_signal)

        assert not decision.approved
        assert "kill_switch" in decision.rejection_reason.lower()

    def test_different_strategy_not_halted(self, default_risk_config):
        """Loss streak in strategy A does not halt strategy B."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        for _ in range(10):
            engine.record_trade(create_trade(-50.0, -1.0, "bad_strategy"))

        good_signal = Signal(
            strategy="good_strategy",
            symbol="MSFT",
            direction=Direction.LONG,
            entry_price=300.0,
            stop_price=295.0,
            target_price=315.0,
            timestamp=date(2023, 6, 15),
            strength=0.8,
        )
        decision = engine.evaluate(good_signal)

        assert decision.approved

    def test_normal_state_no_throttle(self, default_risk_config, sample_signal):
        """Normal state: full 1% R, no throttling."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        decision = engine.evaluate(sample_signal)

        assert decision.approved
        assert decision.shares == 20
        assert decision.risk_amount == 100.0


# ============================================================================
# Integration Tests
# ============================================================================


class TestRiskEngineIntegration:
    """Test full risk engine pipeline integration."""

    def test_full_pipeline_approval(self, default_risk_config, sample_signal):
        """Signal passes all risk checks."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        decision = engine.evaluate(sample_signal)

        assert decision.approved
        assert decision.shares > 0
        assert decision.risk_amount > 0
        assert decision.rejection_reason == ""

    def test_equity_updates_correctly(self, default_risk_config):
        """Equity and peak tracking work correctly."""
        engine = RiskEngine(default_risk_config, initial_equity=10000.0)

        assert engine.equity == 10000.0
        assert engine.peak_equity == 10000.0
        assert engine.current_drawdown == 0.0

        engine.update_equity(11000.0)
        assert engine.equity == 11000.0
        assert engine.peak_equity == 11000.0
        assert engine.current_drawdown == 0.0

        engine.update_equity(10000.0)
        assert engine.equity == 10000.0
        assert engine.peak_equity == 11000.0
        assert engine.current_drawdown == pytest.approx(1000.0 / 11000.0)
