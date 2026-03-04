# Q-005: Kill Switch Architecture — Unresolved

**Date:** 2026-03-03
**Status:** FLAGGED — regime-based release (Option A) now conflicts with D-033; needs new resolution

---

## The Question

How do we design the kill switch release mechanism without redundancy with
the regime filter already in the strategy layer?

---

## Context

**Current architecture:**
```
Strategy.compute_signals()
    │
    ├─ [regime filter] BEAR/NEUTRAL → return [] (no signal)
    │
    └─ BULL → signal → RiskEngine.evaluate()
                            │
                            └─ [kill switch] → fire/pass
```

**The redundancy identified:**
- Kill switch can only be evaluated when regime = BULL (strategy blocks otherwise)
- So "wait for BULL to release kill switch" is tautologically true — signals
  only flow when already BULL
- But kill switch can also fire *during* BULL (bad recent trades in good market)
  → regime-based release makes no sense there, already in BULL

**The actual problem:**
Kill switch rolling window accumulates bad trades from a past period and never
flushes. Regime filter handles "don't trade in bad regimes." Kill switch should
handle "is recent performance within this regime acceptable?" — currently muddled.

---

## Options Discussed

**Option A — Per-regime-cycle window (recommended at time of writing)**
Reset performance window each time regime transitions to BULL. Kill switch only
evaluates performance within the current BULL cycle. Old bad trades from past
cycles never pollute current evaluation.

Pro: clean separation of concerns, no persistent state, implicit release.
Con: user flagged a blindspot not yet articulated.

**Option B — Time-windowed trades (simpler)**
Use "trades in last X calendar days" instead of "last N trades." Old bad trades
age out naturally. No regime awareness in kill switch.

Pro: simplest. Con: arbitrary time window, ignores regime structure.

**Option C — Persistent triggered state + N-trade probation**
Kill switch fires → TRIGGERED=True. Release: at regime transition to BULL,
allow N probationary trades, re-evaluate. Re-trigger or release.

Pro: evidence-based release. Con: complex state machine, circular if probation
trades are also bad.

---

## Blindspot

User felt something wasn't right with the analysis above but wanted time to
think it through. Return to this after the architectural discussion on
[topic TBD from next conversation segment].

---

## Update (2026-03-03)

D-033 established that regime is a risk modifier, not a gate. This invalidates
Option A (per-regime-cycle window) as the kill switch release mechanism — it ties
kill switch release to regime transitions, which is regime-switching logic.

Kill switch release should be **performance-based or time-based**, not regime-based:
- **Time-based**: N trading days cooldown after trigger fires (simple, no regime coupling)
- **Performance-based**: rolling window naturally flushes as new trades come in
  (this is already how the window works — just needs enough time)
- **Paper trading recovery**: strategy proves recovery on paper before re-engaging live
  (future — requires live execution layer)

The "blindspot" the user flagged may have been precisely this: that regime-based
release is just regime-switching by another name. Resolution pending.

## Related

- `design/09-kill-switch-release.md` — current design doc (will need revision)
- `design/10-multi-strategy-portfolio.md` — portfolio context
- D-031 in decisions log — will need revision once resolved
