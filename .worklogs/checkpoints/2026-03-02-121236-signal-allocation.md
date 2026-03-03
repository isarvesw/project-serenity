# Checkpoint: Signal Allocation Strategy

**Date:** 2026-03-02 12:12
**Session:** Signal allocation & backfill design (continuation)

---

## Summary

Continued architectural deep dive with focus on operational details between night scanner and morning executor. Identified critical gap: two-stage validation (Level 1: portfolio constraints, Level 2: execution validation) can leave capacity unused if Level 2 rejects signals. Evaluated three approaches, decided on Option B (no backfill) for Stage 1 based on capital size, signal frequency, and simplicity priority.

---

## What Changed

### Documentation Created

**Design doc:**
- `.worklogs/design/03-signal-allocation-backfill.md` — Complete analysis of backfill strategies, three options compared, Stage 1 decision rationale

### Decisions Logged

**D-026:** Signal allocation strategy — No backfill for Stage 1 (Option B)
- Accept occasional under-allocation (1-2 trades/day)
- Upgrade to backfill only if chronic under-utilization (<70%) and capital grows (>$50k)
- New component required: `SignalPrioritizer` (ranks signals by quality)

---

## Key Architectural Insight

### The Two-Stage Validation Problem

**Discovered interaction between validation stages:**

```
Night (Level 1 - Portfolio Constraints):
  - 10 signals generated
  - Heat cap allows 5 → approve best 5
  - Save 5, discard other 5

Morning (Level 2 - Execution Validation):
  - Load 5 pending
  - 2 rejected (gaps/corporate actions)
  - Execute 3

Result: Under-allocated (capacity for 5, used 3)
Question: Should we backfill from the discarded 5?
```

**The feedback loop:** Level 2 rejections invalidate Level 1 decisions. Capacity opens up that wasn't anticipated.

---

## Three Options Evaluated

### Option A: Two-Pass with Backfill (Optimal Allocation)

**Design:**
- Night: Save approved (5) + waitlist (top 10 backups)
- Morning: If rejections occur, backfill from waitlist
- Re-run Level 1 + Level 2 on backfill candidates

**Pros:** 90-95% capital utilization (optimal)
**Cons:** High complexity, heavy morning executor, cascading edge cases

**Use case:** Large capital (>$100k), low signal frequency, want maximum utilization

### Option B: Conservative (No Backfill)

**Design:**
- Night: Save approved (5) only, discard rejected
- Morning: Execute validated (3), accept under-allocation
- No backfill logic

**Pros:** Simple, lightweight morning executor, easy to test
**Cons:** 70-85% utilization (some capacity left unused)

**Use case:** Small/medium capital (<$50k), high signal frequency, simplicity priority

### Option C: Deferred Allocation (Morning Decides)

**Design:**
- Night: Save all candidates (10), no Level 1 selection yet
- Morning: Level 2 first → Level 1 on survivors → execute best

**Pros:** 90-95% utilization, no backfill needed
**Cons:** Heavy morning executor, time pressure at 9:25 AM

**Use case:** Want optimal allocation without backfill complexity

---

## Decision: Option B for Stage 1

### Why Option B is Correct

**1. Tomorrow comes quickly**

Under-allocation on one day smooths out over weeks:
```
Mon: 3/5 executed (60% utilization)
Tue: 4/5 executed (80%)
Wed: 5/5 executed (100%)
Thu: 3/5 executed (60%)
Fri: 5/5 executed (100%)

Weekly avg: 80% utilization (acceptable)
```

Those 2 empty Monday slots get filled by Tuesday's signals.

**2. Capital efficiency over time, not per day**

For swing strategies with overlapping positions:
```
Typical week (5R heat cap):
Mon: Open 3 positions (3R deployed)
Tue: Open 2 more (5R deployed — AT CAP)
Wed-Fri: At or near cap (can't take new anyway)

Avg heat: 4.4R / 5R = 88% deployed
```

By mid-week, typically at heat cap. Monday's under-allocation is irrelevant.

**3. Stage 1 constraints make backfill marginal**

- Capital: $5k-$15k (small)
- Max positions: ~5 concurrent
- Universe: S&P 500 (plenty of signals)
- Strategy: Swing (high turnover)
- Signal frequency: 8-12/day

**Backfill benefit:** 1-2 extra trades/day = ~5-10% better utilization = ~$100/year on $10k account

**Backfill cost:** 200-300 LOC, heavy morning executor, cascading edge cases, 2 weeks dev time

**Not justified for Stage 1.**

**4. Data-driven upgrade path**

Track metric in daily portfolio snapshot:
```python
daily_utilization = actual_heat_r / max_heat_r
```

After 90 days, if:
- Avg utilization <70% (chronic under-utilization)
- AND capital grows >$50k (meaningful $$ impact)
- AND signal frequency stays high (8-12/day)
- AND rejection rate >20%

**THEN upgrade to Option A** (backfill). Otherwise stay simple.

---

## New Component Required: SignalPrioritizer

Even without backfill, need to **rank signals** when more generated than capacity allows:

```python
# src/serenity/portfolio/prioritizer.py (new)

class SignalPrioritizer:
    """Ranks signals by quality when portfolio can't accommodate all."""

    def prioritize(self, signals: list[Signal],
                   portfolio_state: PortfolioState) -> list[Signal]:
        """
        Returns: Signals ranked by quality (best first)
        """
        # 1. Score by: strength + R:R ratio + confluence
        scored = [(s, self._score(s)) for s in signals]

        # 2. Filter earnings (remove if earnings < 3 days)
        filtered = self._filter_earnings(scored)

        # 3. Dedup symbols (if multiple strategies signal same symbol)
        deduped = self._dedup_symbols(filtered, portfolio_state)

        # 4. Sort by score (descending)
        return sorted(deduped, key=lambda x: x[1], reverse=True)
```

**Scoring formula:**
```
score = 0.4 × signal_strength + 0.3 × RR_ratio + 0.3 × confluence
```

**This component is needed regardless of backfill choice** — handles the "10 signals, 5 capacity" problem at Level 1.

---

## Implementation (Option B)

### Night Scanner (4:30 PM)

```python
# 1. Generate signals (all strategies)
raw_signals = generate_all_signals()

# 2. Filter (signal pipeline + compliance)
filtered = filter_signals(raw_signals)

# 3. NEW: Prioritizer (rank by quality)
ranked = prioritizer.prioritize(filtered, portfolio_state)

# 4. Risk engine evaluation (in priority order)
approved = []
for signal in ranked:
    decision = risk_engine.evaluate(signal)
    if decision.approved:
        approved.append((signal, decision))

# 5. Save approved only (no waitlist)
db.save_pending_signals(approved)
# Rejected signals discarded permanently
```

### Morning Executor (9:25 AM)

```python
# 1. Load pending signals
pending = db.load_pending_signals()

# 2. Corporate action checks
pending = filter_corporate_actions(pending)

# 3. Level 2 validation
validated = []
for signal in pending:
    if validate_entry(signal, current_price):
        validated.append(signal)
    else:
        db.mark_cancelled(signal)

# 4. Execute (no backfill)
execute_orders(validated)
# If under-allocated, tomorrow's scan fills the gap
```

**Key:** No waitlist, no backfill, lightweight morning executor.

---

## User's Validation of Simplicity

**User question:** "Why not Option B? We're leaving capital on table, but the next day fills it. Is it catastrophic?"

**Answer:** No, not catastrophic. User's intuition was correct:
- Daily under-allocation is temporary (smooths out over weeks)
- Capital efficiency measured over time, not per day
- For Stage 1 capital ($5k-$15k), backfill gains are marginal (~$100/year)
- Simplicity enables faster iteration (learning phase priority)

**User pushed back on complexity** → validated that Option B is the right choice for Stage 1.

---

## Current State

### Architecture Clarity

**Two-step execution model now fully defined:**

```
Night Scanner (4:30 PM):
  ├─ Generate signals (all strategies)
  ├─ Signal pipeline (regime, volatility, volume)
  ├─ Compliance layer (blacklist, direction)
  ├─ NEW: Prioritizer (score, rank, filter earnings, dedup)
  ├─ Risk engine (evaluate in priority order)
  └─ Save approved signals (no waitlist)

Morning Executor (9:25 AM):
  ├─ Load pending signals
  ├─ Corporate action checks
  ├─ Level 2 validation (gaps, price checks)
  ├─ Execute validated signals
  └─ No backfill (accept under-allocation)
```

**Complete validation pipeline:**
1. **Universe filter** (blacklist at data level)
2. **System health check** (circuit breakers)
3. **Strategies** (generate signals)
4. **Signal pipeline** (regime, volatility, volume)
5. **Compliance** (direction, sector limits)
6. **Prioritizer** (rank by quality) ← NEW
7. **Risk engine** (Level 1: sizing, heat, clusters)
8. **Corporate actions** (morning check) ← Level 2
9. **Entry validation** (gaps, price vs stop) ← Level 2
10. **Execution** (submit orders)

---

## Decisions Summary (Session Total)

### First Checkpoint (D-014 through D-025)
- D-014: Stage 1 validation pipeline
- D-015: Three tiers of strategy changes
- D-016: Terminology (Gates → Validation Phases)
- D-017: Data refresh strategy
- D-018: Time horizon is emergent
- D-019: Stop loss methods
- D-020: Risk per trade (R) is universal
- D-021: Timeframe is daily
- D-022: Universal rules architecture
- D-023: Two-step execution model
- D-024: Execution timing (9:30 AM)
- D-025: Corporate actions handling

### This Checkpoint (D-026)
- D-026: Signal allocation — no backfill for Stage 1

**Total decisions logged today:** 13

---

## What To Do Next

### Immediate Priorities

**1. Implement SignalPrioritizer (new component)**
- Create `src/serenity/portfolio/prioritizer.py`
- Implement scoring logic (strength + R:R + confluence)
- Add earnings filter (placeholder for now)
- Add symbol deduplication
- Wire into night scanner

**2. Update night scanner architecture**
- Add prioritizer step between compliance and risk engine
- Pass portfolio state to prioritizer (for dedup)
- Update to save approved signals only (confirm no waitlist)

**3. Confirm morning executor is lightweight**
- Review current backtest engine exit checks
- Ensure morning executor only does Level 2 (no Level 1 re-run)

### Next Session Options

**Option A: Start Fresh Strategy Development** (still recommended)
- Define hypothesis and parameters
- Implement strategy class
- Enter Lab validation

**Option B: Implement SignalPrioritizer**
- Build the new component
- Test scoring formula
- Wire into scanner

**Option C: Build Paper Trading Infrastructure**
- Implement night scanner script
- Implement morning executor script
- Add corporate action checker

**Recommendation:** Option A (fresh strategy) — all the architecture is defined, time to validate it with real implementation.

---

## Files Modified

**Documentation:**
- `.worklogs/01-decisions-log.md` — added D-026
- `.worklogs/design/03-signal-allocation-backfill.md` — created (comprehensive analysis)

---

## Session Statistics

**Combined session (both checkpoints):**
- **Duration:** ~3.5 hours total
- **Decisions logged:** 13 (D-014 through D-026)
- **Design docs created:** 3 (execution timing, corporate actions, signal allocation)
- **Architecture docs created:** 1 (codebase walkthrough)
- **Lines documented:** ~4,200 LOC mapped + 3 design explorations

---

## Notes

- User challenged complexity assumptions with excellent questions ("Why not just simple Option B?")
- User's intuition about daily under-allocation being non-catastrophic was validated
- Data-driven upgrade path ensures simplicity for Stage 1, complexity only when justified
- All major operational concerns now addressed with clear architectural decisions
- System is comprehensively designed — ready to onboard first new strategy
