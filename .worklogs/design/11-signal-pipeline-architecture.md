# Design: Signal Pipeline Architecture

**Created:** 2026-03-03
**Status:** DRAFT — open items, needs user input before implementation
**Related:** `design/09-kill-switch-release.md`, `design/10-multi-strategy-portfolio.md`
**Questions:** `questions/Q-006-signal-pipeline-design.md`

---

## Motivation

As the system evolves from single-strategy to multi-strategy, the signal
filtering pipeline needs a clear, layered architecture where each phase has
unambiguous responsibility. Several filters currently live in ad-hoc places
(regime in strategy, kill switch in risk engine, universe in builder). This
doc proposes a principled ordering.

---

## Key Principle: Global vs Per-Strategy

The most important architectural insight from the design discussion:

**Regime, VIX threshold, and kill switch are all per-strategy, not global.**

- A global regime gate breaks mean reversion (which trades BEAR/NEUTRAL)
- A global VIX gate breaks volatility strategies (which want high VIX)
- A global kill switch would halt mean reversion because pullback is performing poorly

Only truly universal market conditions (exchange closures, circuit breakers)
belong in a global gate. Everything else is strategy-specific.

---

## Current Best Proposal

```
Phase 0   Universe        Restricted + Ethical deny list + Liquidity
          (monthly)              ↓ tradeable symbol set

Phase 1   Global Gates    Market closed / exchange circuit breaker
          (per day)       Portfolio kill switch (total DD > threshold)
                          [other global emergencies — reserved]
                                 ↓ GO / NO-GO globally

Phase 2   Per-Strategy    ┌─ 2a. Strategy condition gates
          Screening       │       VIX hard gate (per-strategy threshold)
          (per strategy)  │       kill switch (per-strategy performance)
                          │            ↓ GO / NO-GO for this strategy today
                          └─ 2b. Entry criteria scanner
                                  setup conditions (pullback, MA, volume...)
                                       ↓ candidate signals

Phase 3   Signal          Already hold symbol?
          Validation      Wash sale check (lost trade in symbol < 30 days?)
          (per signal)           ↓ validated signals

Phase 4   Risk Approval   Cluster limits (sector, strategy)
          (per signal)    Heat cap
                          Position sizing (R%, VIX adjustment ≠ VIX gate)
                          Regime risk modifier ← regime lives here now
                            (r_scale, heat_cap_scale per current regime)
                          Portfolio drawdown throttle
                                 ↓ approved orders
```

> **Note (2026-03-03):** Regime gate removed from Phase 2a per `design/12-regime-as-risk-modifier.md`
> and D-033. Regime is not a condition gate — it is a risk modifier applied in Phase 4.
> The strategy generates signals in all regimes; the risk engine scales position size
> and heat cap based on current regime state.

---

## Resolved Items

- **Regime** — Phase 4 risk modifier (NOT a Phase 2a gate). See `design/12-regime-as-risk-modifier.md`.
  Strategies run in all regimes; regime scales R and heat cap in the risk engine.
- **VIX appears twice**: Phase 2a as per-strategy hard gate (e.g. pullback halts if VIX > 40),
  Phase 4 as sizing reduction (different concerns — gate vs continuous adjustment)
- **Kill switch** — per-strategy Phase 2a, performance-based safety valve
- **Wash sale** — Phase 3, per-signal (time-dependent, can't be static Phase 0)
- **Ethical deny list** — Phase 0, static universe construction. Symbols only,
  grouped by category in config (tobacco, weapons, private_prisons, etc.). See D-038.

---

## Open Items (murky — needs deeper thought)

### 1. Kill switch placement within the flow
Currently in RiskEngine (Phase 4). Proposed: move to Phase 2a (condition gates).
But: does moving kill switch out of the risk engine break the clean separation
between "should we trade today?" (Phase 2) and "how much should we risk?"
(Phase 4)? Is kill switch closer to a risk decision or a market condition?

### 2. Regime gate currently in the strategy itself
`PullbackStrategy.compute_signals()` calls `detect_regime()` internally.
This works but couples strategy logic to a macro filter. Should the regime
gate be applied externally (by a Phase 2a runner) so strategies are pure
signal generators? Or is it reasonable for strategies to self-gate on regime?

### 3. Phase 1 — is it worth having?
With regime/VIX/kill switch all moving to Phase 2a, Phase 1 is nearly empty
(just market closures). Is an explicit Phase 1 worth keeping as an
architectural slot for future global gates, or is it premature?

### 4. Where does the multi-strategy kill switch live?
Per D-032, the per-strategy kill switch is correct. But should there also be
a portfolio-level kill switch (halt ALL strategies if portfolio drawdown > X%)?
If so, that would live in Phase 1 as a true global gate.

### 5. Interaction between Phase 2a and Phase 2b
If Phase 2a (condition gates) fails for a strategy, Phase 2b (scanner) doesn't
run. But the condition gates need to run per-strategy, meaning Phase 2 iterates
over strategies, not symbols. How does this interact with the current engine
design where `compute_signals()` is called per-strategy per-day?

---

## Current Implementation State (for reference)

| Filter | Current location | Proposed location |
|---|---|---|
| Restricted symbols | Universe builder | Phase 0 |
| Ethical deny list | Universe deny list (partial) | Phase 0 (extend) |
| Liquidity/universe | Universe builder | Phase 0 |
| Regime gate | Strategy.compute_signals() | Phase 2a |
| VIX sizing adjustment | RiskEngine (Step 3) | Phase 4 (stays) |
| VIX hard gate | Not implemented | Phase 2a |
| Kill switch | RiskEngine.evaluate() | Phase 2a (proposed) |
| Already have position | RiskEngine.evaluate() | Phase 3 or 4 |
| Wash sale | Not implemented | Phase 3 |
| Cluster limits | RiskEngine (Step 5) | Phase 4 (stays) |
| Position sizing | RiskEngine (Steps 2-4) | Phase 4 (stays) |
