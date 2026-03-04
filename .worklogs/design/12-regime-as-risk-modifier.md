# Design: Regime as Risk Modifier

**Created:** 2026-03-03
**Status:** CONFIRMED — supersedes `design/08-market-regime-filter.md`
**Source:** `docs/ai-chats/deep-dives/08-strategies-vs-regimes.md`
**Related:** `design/11-signal-pipeline-architecture.md`, `design/13-config-and-experiment-architecture.md`

---

## Core Principle

> **Strategies should not be switched *because* of regimes.
> Strategies should *experience* regimes and adapt through risk controls.**

Regime is an environmental signal, not a strategy selector. The strategy stays on.
The risk engine adjusts how aggressively it operates.

---

## The Wrong Model (what we had)

```
regime = BEAR  →  use_regime_filter=true  →  return []  →  zero trades
regime = BULL  →  trade normally
```

This is a binary gate baked into the strategy layer. Problems:

- **Misclassification risk**: you rarely know the regime in real time — markets
  transition gradually. The gate fires too early or too late.
- **Overfitting risk**: labeling historical regimes is hindsight. The model learns
  the past perfectly and degrades on unseen data.
- **Complexity explosion**: every strategy needing its own regime-switch logic
  is unmaintainable at scale.
- **Wrong layer**: the strategy's job is to find setups. The risk engine's job
  is to decide how much capital to commit.

**The current `use_regime_filter` in `pullback_minimal.yaml` is this wrong model.**
It should be removed from the strategy layer.

---

## The Right Model

```
regime = BEAR     →  r_scale=0.3,  heat_cap_scale=0.3,  max_new_entries=1
regime = NEUTRAL  →  r_scale=0.6,  heat_cap_scale=0.6,  max_new_entries=2
regime = BULL     →  r_scale=1.0,  heat_cap_scale=1.0,  max_new_entries=unlimited
```

The strategy runs in all regimes. It generates signals in all regimes.
The risk engine throttles how many it approves and how large they are.

**Key insight:** if losses are small in unfavorable regimes, favorable regimes
will dominate long-term expectancy. Your job is not to avoid bad regimes perfectly.
Your job is to **survive them cheaply.**

---

## Regime States → Risk Adjustments

| Regime | R scale | Heat cap scale | Max new entries/day | Intent |
|---|---|---|---|---|
| BULL | 1.0× | 1.0× | unlimited | Full deployment |
| NEUTRAL | 0.5× | 0.5× | 2 | Reduced exposure, still active |
| BEAR | 0.25× | 0.25× | 1 | Minimal exposure, survive cheaply |

*These are starting defaults. All multipliers are configurable in the regime overlay.*

**Why not zero in BEAR?**
- Some setups work in any regime. Cutting to zero is regime-switching by another name.
- A small position allows the strategy to stay calibrated on live data.
- At 0.25× R, a losing trade costs 1/4 of a normal loss. The cost of staying active
  is low; the cost of complete blindness (missing a regime turn) is high.

---

## Where This Lives in the Pipeline

```
Phase 0   Universe        (unchanged)
Phase 1   Global Gates    (unchanged — market closures only)
Phase 2   Per-Strategy    Strategy generates signals in ALL regimes
                          No regime gate here
Phase 3   Signal Validation  (unchanged — wash sale, already held)
Phase 4   Risk Approval   ← regime adjustments applied here
                          risk_engine.evaluate(signal, regime=current_regime)
                          → scales R, heat cap, entry frequency by regime
```

The regime signal is read once per day (same `detect_regime()` call as before)
and passed to the risk engine, not to the strategy.

---

## Implications for Existing Design

### Kill switch (design/09)
D-031 tied kill switch release to "regime turns BULL." This was regime-switching
logic leaking into the kill switch. Kill switch is a safety valve about
**performance**, not market conditions. Its release condition should be
performance-based (rolling window clears) or time-based — not regime-based.
See D-031 FLAGGED in decisions log.

### Signal pipeline (design/11)
Phase 2a listed "regime gate" as a per-strategy condition gate. Remove.
Regime moves to Phase 4 as a risk adjustment input.

### Multi-strategy portfolio (design/10)
The regime-strategy matrix used "sits out" language (✅/⬜). This implied
binary switching. Correct framing: every strategy runs in every regime
at different exposure levels. Capital is never fully withdrawn from a strategy;
it is throttled up or down.

---

## Regime Overlay Design

Regime adjustments are delivered via overlays (see `design/13-config-and-experiment-architecture.md`).
They live in `config/overlays/regime/` and are strategy-agnostic.

```yaml
# config/overlays/regime/three_state_spyma.yaml
description: Three-state SPY 200MA regime with graduated risk scaling

detection:
  method: spy_200ma_slope
  ma_period: 200
  slope_period: 20
  slope_threshold: 0.005     # 0.5% rise over slope_period = BULL

risk_adjustments:
  BULL:
    r_scale: 1.0
    heat_cap_scale: 1.0
    max_new_entries: null    # unlimited
  NEUTRAL:
    r_scale: 0.5
    heat_cap_scale: 0.5
    max_new_entries: 2
  BEAR:
    r_scale: 0.25
    heat_cap_scale: 0.25
    max_new_entries: 1
```

Applied to any strategy via CLI:
```bash
python cli/backtest.py --strategy pullback_v1 --overlay regime/three_state_spyma
```

Or as an axis in a grid sweep:
```yaml
# pullback_flatgrid.yaml
axes:
  overlay.regime: [regime/three_state_spyma, none]
```

---

## Implementation Plan (deferred — not yet built)

1. Remove `use_regime_filter` from `PullbackStrategy.compute_signals()`
2. Remove regime params from strategy YAML configs
3. Add `current_regime: MarketRegime` parameter to `RiskEngine.evaluate()`
4. Add regime multiplier lookup in risk engine (reads from overlay config)
5. Pass `detect_regime()` result from backtest runner to risk engine daily
6. Add regime overlay config model to `src/serenity/config/models.py`
7. Update backtest runner to load and apply regime overlay when specified

---

## Open Questions

- Should BEAR allow entries at all, or is 0.25× still too permissive?
  Start with 0.25× and let the grid sweep answer this empirically.
- Should the regime throttle apply to exits too (e.g., tighter trailing in BEAR)?
  Likely no — exits should be driven by price action, not regime.
- VIX overlay: separate from regime or a combined signal?
  Keep separate — VIX and trend regime are different concerns.
