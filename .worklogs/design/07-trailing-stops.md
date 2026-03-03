# Design Note: Trailing Stops

**Status:** Approved for implementation
**Priority:** High — directly impacts strategy profitability
**Depends on:** None (self-contained in backtest engine)

---

## What a Trailing Stop Is

A **fixed stop** is set at entry and never moves. You buy at $100, stop at $95 — it stays at $95 until the trade closes, regardless of what price does in between.

A **trailing stop** moves up as price moves in your favour, locking in gains progressively. If you buy at $100 with a $5 trailing stop and price runs to $120, the stop has trailed up to $115. If price then reverses to $115, you exit at $115 with a $15 gain — far better than getting stopped at $95 or waiting rigidly for a fixed target.

---

## Current Configuration

```yaml
# config/strategies/pullback/pullback_minimal.yaml
exit_rules:
  primary_target_r: 2.5        # Fixed target — exit here
  trailing:
    method: atr                # Trail by ATR distance
    atr_multiple: 1.0          # 1 ATR below running high
    activate_after_r: 2.5      # Trail only kicks in after 2.5R profit
```

The intent is a **two-phase exit**:
1. Phase 1: Ride with a fixed stop, targeting 2.5R
2. Phase 2: Once 2.5R is hit, switch to trailing — let the trade run

---

## Current Gap (Backtest Limitation)

The backtest engine's `_check_exits()` only handles fixed stop and fixed target. The trailing config is read and stored but never executed. This means:

- Every winner exits **exactly** at 2.5R — the target is a hard close
- `position.current_stop` is set at entry and never updated mid-trade
- Trades that would have run to 4R, 6R, 8R are cut at 2.5R

**Evidence from the full-universe backtest (2022–2024, 466 stocks):**
- Avg winner: $197 (~2.5R)
- Largest winner: $287 (~2.5R)
- Max hold: 297 days — some positions held nearly a year, catching real trends

The near-identical avg and max winner is the fingerprint of a capped exit. Every winner exits at the same ceiling.

---

## Why It Matters for Low Win-Rate Strategies

With a 28.7% win rate and 1R average loss, breakeven requires avg winner ≈ 2.5× avg loser:

```
Expectancy = (0.287 × avg_win_R) - (0.713 × 1R) = 0
avg_win_R  = 0.713 / 0.287 ≈ 2.49R
```

The strategy is right at the mathematical edge — capped exactly at breakeven. Any rightward shift in the winner distribution flips expectancy positive. If trailing stops allow even 10–15% of winners to run to 5R+, the math changes substantially:

```
Scenario: 10% of winners run to 6R instead of 2.5R
New avg_win_R ≈ (0.9 × 2.5R) + (0.1 × 6R) = 2.25R + 0.6R = 2.85R
Expectancy  = (0.287 × 2.85R) - (0.713 × 1R) = 0.82 - 0.71 = +0.11R
```

---

## Two-Phase Exit Lifecycle (Post-Implementation)

```
Entry
  │
  ├─ Initial stop placed (fixed, ATR-based from stop_rules)
  │
  │  [Phase 1: Fixed target]
  │
  ├─ Stop hit below entry ──► STOP_HIT exit (unchanged)
  │
  ├─ Price hits 2.5R ──────► trailing ACTIVATES (target becomes trigger)
  │
  │  [Phase 2: Trailing]
  │
  ├─ Each bar: current_stop = max(current_stop, high - 1×ATR)
  │
  └─ current_stop hit from above ──► TRAILING_STOP exit
```

---

## Implementation Scope

Changes are contained to `src/serenity/execution/backtest/engine.py`:

1. **`_check_exits()`** — two additions:
   - After Phase 1 target is hit: don't close, set `position.trailing_active = True`, initialise trailing stop
   - When trailing is active: update `current_stop` each bar (ATR-based high watermark), check if low crossed stop

2. **`Position` model** — add `trailing_active: bool = False` flag (or derive from `current_stop > initial_stop`)

3. **`ExitReason` enum** — add `TRAILING_STOP` value for clear attribution in the trade journal

4. **ATR access in `_check_exits()`** — trailing needs the current ATR. Options:
   - Pre-compute ATR per symbol per date and pass into the engine (clean but more plumbing)
   - Compute ATR inline from the rolling bar data available in `data_by_date` (simpler, self-contained)

---

## Configuration Notes

- `activate_after_r` and `primary_target_r` are currently both 2.5 — the trail activates exactly when the fixed target would have triggered. This is intentional: "don't exit at 2.5R, switch to trailing instead."
- Different strategies can set `activate_after_r` lower (e.g. 1.5R) to trail earlier
- `atr_multiple` controls how tight the trail is — 1.0 ATR is loose (captures big moves), 0.5 ATR is tighter (locks in gains faster but gets stopped out sooner)

---

## Related Decisions

- See `01-decisions-log.md` for the exit rules decision (D-0XX)
- Sector limits and volatility adjustment are separate enhancements — see tasks #4 and #5
