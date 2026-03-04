# Q-006: Signal Pipeline Architecture — Needs Your Input

**Date:** 2026-03-03
**Status:** RESOLVED — all questions answered
**Related:** `design/11-signal-pipeline-architecture.md`

---

## Context

We sketched a multi-phase signal pipeline but hit murkiness around where
certain filters belong. The high-level structure feels right but the details
need your instinct before we implement. Take your time on this one — the
decisions here will shape the architecture for a long time.

---

## Questions

### Q1: Kill switch — risk decision or market condition?

The kill switch checks recent performance and halts trading when it's bad.
Two possible framings:

**Option A — Market condition (Phase 2a, alongside regime/VIX)**
"Based on how I've been performing, conditions are not right for me to trade."
Lives outside the risk engine. Strategy runner checks it before calling scanner.

**Option B — Risk decision (Phase 4, stays in risk engine)**
"I have a signal but given recent performance I won't approve it."
Stays where it is. Risk engine has full context (trade history, drawdown).

Which framing feels right to you? Does the kill switch belong with
"should we trade today?" or "should we approve this specific signal?"

---

### Q2: Should strategies be pure signal generators?

Currently `PullbackStrategy.compute_signals()` calls `detect_regime()`
internally and returns [] if not BULL. This couples the strategy to a macro
filter it doesn't own.

**Option A — Strategy self-gates on regime**
Keep as-is. Strategy decides its own operating conditions.
Pro: self-contained. Con: strategies need spy_data injected; regime logic
scattered across strategy files.

**Option B — External regime gate applied before calling scanner**
Strategy is a pure signal generator. Phase 2a applies the regime gate
externally based on the strategy's declared regime_affinity config.
Pro: clean separation; strategies don't know about SPY.
Con: more infrastructure; strategy must declare its affinity explicitly.

---

### Q3: Portfolio-level kill switch?

Should there be a global kill switch that halts ALL strategies if the total
portfolio drawdown exceeds a threshold (e.g. 25%)?

This would be a true Phase 1 global gate — the only one besides market closures.
Per-strategy kill switches still exist independently.

Yes / No / Maybe later?

---

### Q4: Wash sale — how important is this for Stage 1?

Wash sale rule: can't claim a tax loss if you repurchase the same security
within 30 days of selling at a loss.

For Stage 1 ($5k-$15k, research/learning stage), this is more of a
tax optimization concern than a trading blocker. Options:

**Option A** — Implement now in Phase 3 (per-signal check against trade history)
**Option B** — Flag as a warning only (log it, don't block the trade)
**Option C** — Defer to Stage 2 (live trading with real tax consequences)

---

### Q5: Ethical deny list — symbol-level or sector-level or both?

Currently the universe deny list is symbol-specific. For ethical filtering:

**Option A** — Symbols only (explicit list: MO, PM, LMT, RTX, etc.)
**Option B** — Sectors only (exclude entire GICS sectors: Tobacco within
  Consumer Staples, Aerospace & Defense within Industrials, etc.)
**Option C** — Both (sector exclusion + specific symbol overrides)

Which approach fits your values and maintenance preference?
A sector-level block is lower maintenance but may exclude some companies
you're fine trading. Symbol-level is precise but requires ongoing curation.

---

## How to Respond

Come back to this file and add your answers below. No rush — this shapes
the architecture for the whole pipeline so it's worth thinking through.

---

## Your Answers

### Q1: Kill switch — risk decision or market condition?
**Answered (D-033, 2026-03-03):** Neither framing from the original options.
Kill switch is a **performance safety valve** (Phase 2a). It is not a market
condition (regime is not a gate) and not a risk decision in Phase 4 (it's a
strategy-level halt, not a per-signal sizing decision). It lives in Phase 2a
because it answers "should this strategy operate today?" — based on performance,
not market conditions. The original Option B framing was closest but the reason
was wrong (not "approve this signal" but "halt this strategy").

### Q2: Should strategies be pure signal generators?
**Answered (D-033, 2026-03-03):** Yes — **Option B (external regime gate) is the
right direction, but taken further.** There should be no regime gate at all in
Phase 2a. Strategies are pure signal generators. Regime doesn't gate; it adjusts
risk in Phase 4. The regime overlay patches `risk_adjustments` in the risk engine.
`PullbackStrategy.compute_signals()` should have zero knowledge of SPY regime.

### Q3: Portfolio-level kill switch?
**Answer: Yes** — global Phase 1 gate. Halts ALL strategies if total portfolio
drawdown exceeds threshold (e.g. 25%). Per-strategy kill switches remain independent.
→ D-036 logged.

### Q4: Wash sale — how important for Stage 1?
**Answer: Track now, don't block.** Deep-dive 09 clarified wash sale is a tax
accounting rule, not a trading rule. Implement as a warning/log in Phase 3,
not a gate. Configurable via `track_wash_sales: true` in config.
→ D-037 updated to reflect this.

### Q5: Ethical deny list — symbol-level or sector-level or both?
**Answer: Symbols only, grouped by category.** Config structured as:
```yaml
ethical_denylist:
  tobacco: [MO, PM, BTI, ...]
  weapons: [LMT, RTX, NOC, ...]
  private_prisons: [GEO, CXW, ...]
```
Symbol-level precision, semantic grouping makes it easy to reason about and extend.
Sector-level blocking deferred — can add later without breaking the structure.
→ D-038 logged.
