# Signal Allocation & Backfill Strategy

**Created:** 2026-03-02
**Status:** Design decision — Option B (no backfill) for Stage 1
**Context:** When scanner generates more signals than portfolio can accommodate, how do we handle Level 2 rejections that create capacity? Do we backfill from rejected signals?

---

## The Problem: Two-Stage Validation with Feedback Loop

The two-step execution model (night scanner + morning executor) has two validation stages that interact:

### Level 1: Portfolio/Resource Validation (Night - 4:30 PM)

**After signals pass through signal pipeline + compliance + risk engine:**

**Additional portfolio-level constraints:**
- **Heat cap:** Already at 5R deployed? Can't take all 10 new signals
- **Cluster limits:** Max 3 per strategy, 2 per sector
- **Existing positions:** Already in this symbol?
- **Earnings calendar:** Is earnings announcement within 3 days?
- **Symbol conflicts:** Two strategies signal same symbol — which takes priority?
- **Capital availability:** Enough cash to execute?

**Output:** "Approved signals" (e.g., best 5 of 10 based on ranking + constraints)

### Level 2: Execution Validation (Morning - 9:25 AM)

**Overnight conditions changed:**

**Checks:**
- **Gap tolerance:** Price moved >3% from expected entry
- **Corporate actions:** Splits, mergers, symbol changes
- **Pre-market news:** Major event invalidating thesis
- **Price vs stop:** Is open price already below stop?

**Output:** "Executable signals" (e.g., 3 of 5 approved pass validation)

---

## The Interaction Problem

```
Night (4:30 PM):
  10 signals generated
    ↓
  Level 1: "Heat cap allows 5 trades"
    ↓
  Select best 5, discard other 5
    ↓
  Save 5 as "pending"

Morning (9:25 AM):
  Load 5 pending signals
    ↓
  Level 2: "2 signals cancelled (gaps too large)"
    ↓
  Execute 3 trades

Result: Under-allocated
  - Had capacity for 5
  - Only executed 3
  - Left 2 slots empty

Question: Should we backfill from the original 10?
```

**The feedback loop:** Level 2 rejections create capacity that Level 1 didn't anticipate. Do we fill that capacity?

---

## Three Architectural Options

### Option A: Two-Pass with Backfill (Optimal Allocation)

**Design:**

#### Night Scanner (4:30 PM)

```python
# 1. Generate and filter signals
signals = generate_all_signals()  # 10 signals
filtered = filter_through_pipeline(signals)

# 2. Rank by quality
scored = prioritizer.score_and_rank(filtered)

# 3. Level 1: Portfolio validation
approved = []
waitlist = []
current_heat = get_current_heat()

for signal in scored:
    decision = risk_engine.evaluate(signal)

    if decision.approved:
        approved.append((signal, decision))
    elif decision.reason == "heat_cap_exceeded":
        # Would be approved if capacity existed
        waitlist.append((signal, decision.shares))
    # else: hard reject (don't save)

# 4. Save both
db.save_pending_signals(approved, priority="primary")  # 5 signals
db.save_pending_signals(waitlist[:10], priority="waitlist")  # Top 10 backups
```

#### Morning Executor (9:25 AM)

```python
# 1. Load both lists
primary = db.load_pending_signals(priority="primary")  # 5
waitlist = db.load_pending_signals(priority="waitlist")  # 10

# 2. Corporate actions (filter both lists)
primary = filter_corporate_actions(primary)
waitlist = filter_corporate_actions(waitlist)

# 3. Level 2 on primary
validated_primary = []
for signal in primary:
    if validate_entry(signal, current_price):
        validated_primary.append(signal)
    else:
        db.mark_cancelled(signal)

# 3 of 5 passed → 2 slots available

# 4. Backfill from waitlist
capacity = max_heat_r - current_heat_r(validated_primary)
backfill = []

if capacity > 0 and waitlist:
    for signal in waitlist:
        # Level 2 validation
        if validate_entry(signal, current_price):
            # Re-check Level 1 (portfolio state may have changed)
            decision = risk_engine.evaluate(signal)
            if decision.approved:
                backfill.append((signal, decision))
                capacity -= estimate_risk_r(signal)

                if capacity <= 0:
                    break

# 5. Execute primary + backfill
all_executable = validated_primary + backfill  # 3 + 1 = 4
execute_orders(all_executable)
```

**Result:** Execute 4 trades (3 primary + 1 backfill)

**Pros:**
- Maximizes capital utilization (fills available capacity)
- No opportunity cost (uses best available signals)
- Every slot gets filled if possible

**Cons:**
- **Complex:** Waitlist storage, ranking logic, two-pass validation
- **Heavy morning executor:** Runs Level 1 again (risk engine, portfolio state)
- **Two iterations of Level 2:** Original signals + backfill candidates
- **Edge cases:** What if backfill also rejected? Third pass?
- **More code, more testing**

**When to use:**
- Large capital (>$100k) where full utilization matters
- Small universe (50 stocks) where signals are scarce
- Low signal frequency (positional, 1-2/week) where missing a signal = week of idle capital

---

### Option B: Conservative (No Backfill)

**Design:**

#### Night Scanner (4:30 PM)

```python
# 1. Generate and filter signals
signals = generate_all_signals()  # 10
filtered = filter_through_pipeline(signals)

# 2. Rank by quality
scored = prioritizer.score_and_rank(filtered)

# 3. Level 1: Portfolio validation
approved = []
for signal in scored:
    decision = risk_engine.evaluate(signal)
    if decision.approved:
        approved.append((signal, decision))

# 4. Save approved only (no waitlist)
db.save_pending_signals(approved)  # 5 signals
# Other 5 discarded permanently
```

#### Morning Executor (9:25 AM)

```python
# 1. Load pending
pending = db.load_pending_signals()  # 5

# 2. Corporate actions
pending = filter_corporate_actions(pending)

# 3. Level 2 validation
validated = []
for signal in pending:
    if validate_entry(signal, current_price):
        validated.append(signal)
    else:
        db.mark_cancelled(signal)

# 3 of 5 passed

# 4. Execute (no backfill)
execute_orders(validated)  # 3 trades
# Accept under-allocation (capacity for 5, used 3)
```

**Result:** Execute 3 trades, leave 2 slots empty

**Pros:**
- **Simple:** No waitlist, no backfill logic
- **Lightweight morning executor:** Only Level 2 checks
- **No re-running Level 1:** Risk engine only runs once (at night)
- **Fast execution:** Fewer checks, quicker to market
- **Easy to test:** Fewer scenarios, fewer edge cases

**Cons:**
- **Under-allocation risk:** Leave capacity unused (40% in this example)
- **Opportunity cost:** Could have filled with waitlist signals
- **Capital inefficiency:** If chronic, could deploy only 60-70% of available capital

**When to use:**
- Small/medium capital (<$50k) where daily under-allocation smooths out
- Large universe (500 stocks) with high signal frequency (plenty of signals tomorrow)
- Swing strategies (5-15 day holds) with overlapping positions
- **Stage 1 (learning phase)** — simplicity enables faster iteration

---

### Option C: Deferred Allocation (Morning Decides)

**Design:**

#### Night Scanner (4:30 PM)

```python
# 1. Generate and filter
signals = generate_all_signals()
filtered = filter_through_pipeline(signals)

# 2. Rank by quality
scored = prioritizer.score_and_rank(filtered)

# 3. Save all candidates (no Level 1 selection yet)
db.save_pending_signals(scored, priority="candidates")  # All 10
```

#### Morning Executor (9:25 AM)

```python
# 1. Load all candidates
candidates = db.load_pending_signals(priority="candidates")  # 10

# 2. Corporate actions first
candidates = filter_corporate_actions(candidates)  # 10 → 9

# 3. Level 2 validation
level2_passed = []
for signal in candidates:
    if validate_entry(signal, current_price):
        level2_passed.append(signal)

# 8 passed Level 2

# 4. NOW run Level 1 on the survivors
approved = []
for signal in level2_passed:
    decision = risk_engine.evaluate(signal)
    if decision.approved:
        approved.append((signal, decision))

        if len(approved) >= 5:  # Hit capacity
            break

# 5. Execute
execute_orders(approved)  # 5 trades
```

**Result:** Execute 5 trades (optimal, no backfill needed)

**Pros:**
- No backfill logic (Level 1 runs after Level 2)
- Always fills available capacity (uses post-Level-2 pool)
- Single-pass (no iteration)

**Cons:**
- **Heavy morning executor:** Runs full Level 1 (risk engine, heat calc, portfolio state)
- **Requires current portfolio state at 9:25 AM:** Need to query broker for overnight fills/exits
- **More processing at execution time:** Less pre-computed, more work in morning
- **Time pressure:** If morning logic is slow, might miss 9:30 open

**When to use:**
- Want optimal allocation without backfill complexity
- Can afford heavy morning processing
- Have fast execution infrastructure

---

## Comparison Table

| Dimension | Option A (Backfill) | Option B (No Backfill) | Option C (Deferred) |
|-----------|---------------------|------------------------|---------------------|
| **Capital utilization** | High (90-95%) | Medium (70-85%) | High (90-95%) |
| **Code complexity** | High | Low | Medium |
| **Morning executor weight** | Heavy (runs Level 1 for backfill) | Light (Level 2 only) | Heavy (runs full Level 1) |
| **Number of validations** | 2-3 passes (primary + backfill + maybe 3rd) | 1 pass | 1 pass |
| **Opportunity cost** | Minimal | Some (1-2 trades/day) | Minimal |
| **Edge cases** | Many (backfill rejected, cascade) | Few | Medium (timing, state sync) |
| **Stage 1 suitability** | ❌ Too complex | ✅ Simple, good enough | ⚠️ Complex + time pressure |

---

## Why Option B is Correct for Stage 1

### 1. Tomorrow Comes Quickly

Under-allocation on a single day is **not catastrophic** because you scan daily:

```
Monday:    Execute 3/5 (under-allocated by 2)
Tuesday:   Generate 12 new signals, execute 4/5
Wednesday: Generate 10 new signals, execute 5/5 (full)
Thursday:  Generate 8 new signals, execute 3/5
Friday:    Generate 11 new signals, execute 5/5

Weekly total: 20/25 executed (80% utilization)
```

**Key insight:** Those 2 empty Monday slots get filled by Tuesday's signals. Over weeks/months, single-day under-allocation is statistical noise.

### 2. Capital Efficiency Over Time (Not Per Day)

**Wrong mindset:**
- "I left 40% of my capital idle today! Disaster!"

**Right mindset:**
- "Over the month, I deployed 85% of available capacity" (excellent)

**Math example:**

```
Week 1 (5 max positions at 1R each = 5R heat cap):

Mon: Open 3 new (3R deployed, 2R available)
Tue: Open 2 new (5R deployed — AT CAP)
Wed: No new (5R deployed, no capacity)
Thu: 1 position closed (4R deployed)
     Open 1 new (5R deployed — AT CAP)
Fri: 2 positions closed (3R deployed)
     Open 2 new (5R deployed — AT CAP)

Average heat: 4.4R / 5R = 88% deployed
```

**By mid-week, you're typically at or near heat cap anyway** (positions overlap). Monday's under-allocation is irrelevant.

### 3. Stage 1 Reality Check

**Your actual constraints:**
- **Capital:** $5k-$15k (per thesis Stage 1)
- **Max positions:** ~5 concurrent (at 1% R per trade)
- **Universe:** S&P 500 (500 stocks → plenty of signals)
- **Strategy type:** Swing (5-15 day holds → high turnover)
- **Signal frequency:** ~8-12 signals per day (high)

**Typical scenario:**
```
Day 1: Approve 5, execute 3 → under-allocated by 2
Day 2: Approve 5 (but 3 already open), only take 2 new → at 5R cap
Day 3-7: At or near heat cap (can't take new signals anyway)
```

**The Monday under-allocation doesn't compound.** By Tuesday you're at cap. Backfill would only help if you have unusually high turnover (many positions close overnight).

### 4. When Backfill Actually Matters

**You'd need backfill if:**

| Condition | Impact | Stage 1? |
|-----------|--------|----------|
| **Low signal frequency** | 1-2 signals/week → missing one = week of idle capital | ❌ No (swing = 8-12/day) |
| **Small universe** | 50 stocks → limited opportunities | ❌ No (S&P 500) |
| **Large capital** | >$100k → 5% better utilization = $5k/year extra deployment | ❌ No ($5k-$15k) |
| **Low rejection rate** | <5% Level 2 rejects → backfill rarely helps anyway | ⚠️ Unknown yet |
| **Positional strategy** | Holds 30-60 days → low turnover → empty slots persist | ❌ No (swing = 5-15 days) |

**Stage 1 = none of these apply.** Backfill is premature optimization.

### 5. Complexity vs Benefit

**Backfill adds:**
- Waitlist storage + ranking logic
- Morning executor runs Level 1 (heavy: risk engine, portfolio state)
- Two iterations of Level 2 (original + backfill)
- Edge cases: cascading rejections, third pass
- ~200-300 LOC (prioritizer, backfill logic, tests)

**Backfill gains (Stage 1):**
- 1-2 extra trades per day (occasionally)
- ~5-10% better capital utilization

**Is 5-10% better utilization worth 2x code complexity for a $10k account in Stage 1?** No.

**Estimated impact:**
```
$10k account × 5% better utilization × 20% annual return = $100/year
vs
2 weeks of development time + ongoing maintenance complexity
```

Not worth it.

---

## Decision: Option B for Stage 1, Upgrade Later

### Stage 1 (Now) — Option B

**Implementation:**
- Use Option B (no backfill, no waitlist)
- Accept occasional under-allocation (1-2 trades/day)
- Track metric: `daily_utilization = actual_heat / max_heat`

**Monitoring:**
```python
# In portfolio snapshot (daily)
daily_snapshot = {
    'date': today,
    'max_heat_r': 5.0,
    'actual_heat_r': 3.2,
    'utilization_pct': 64.0,  # 3.2 / 5.0
    'open_positions': 3,
    'signals_generated': 10,
    'signals_approved': 5,
    'signals_executed': 3
}

# After 90 days, analyze
avg_utilization = mean(snapshots['utilization_pct'])

if avg_utilization < 70:
    logger.warning("Chronic under-utilization (<70%) - consider backfill logic")
```

### Stage 2-3 (Later) — Upgrade to Option A if Needed

**Conditions to upgrade:**
1. **Capital grows:** >$50k (better utilization = meaningful $$ impact)
2. **Data shows chronic under-utilization:** <70% avg for 3+ months
3. **Signal frequency stays high:** Still generating 8-12 signals/day
4. **Rejection rate is significant:** >20% of signals rejected at Level 2

**If all four met → implement Option A** (backfill with waitlist).

**If only 1-2 met → stay with Option B** (simplicity wins).

---

## Simplified Architecture (Option B Implementation)

### Night Scanner (4:30 PM)

```python
#!/usr/bin/env python3
# scripts/paper_run_scanner.py

# 1. Fetch today's data
data = data_service.fetch_and_append_today()

# 2. Generate signals (all strategies)
raw_signals = []
for strategy in strategies:
    raw_signals.extend(strategy.compute_signals(data, today))

# 3. Signal pipeline (regime, volatility, volume)
filtered = signal_pipeline.filter(raw_signals, market_context)

# 4. Compliance layer (blacklist, direction)
compliant = compliance_layer.filter(filtered)

# 5. NEW: Prioritizer (score, rank, earnings, dedup)
ranked = prioritizer.prioritize(compliant, portfolio_state)

# 6. Risk engine (evaluate in priority order)
approved = []
for signal in ranked:
    decision = risk_engine.evaluate(signal)
    if decision.approved:
        approved.append((signal, decision))

# 7. Save approved signals only (no waitlist)
db.save_pending_signals(approved)

logger.info(f"Approved {len(approved)}/{len(ranked)} signals for tomorrow")
# Discarded signals are gone — no waitlist saved
```

**Key:** No waitlist. Rejected signals are permanently discarded.

### Morning Executor (9:25 AM)

```python
#!/usr/bin/env python3
# scripts/paper_run_executor.py

# 1. Load pending signals (only approved from last night)
pending = db.load_pending_signals()

# 2. Corporate action checks
ca_checker = CorporateActionChecker(broker)
pending = [s for s in pending if not ca_checker.has_action(s)]

# 3. Level 2: Execution validation
validated = []
for signal in pending:
    current_price = broker.get_quote(signal.symbol)

    if validate_entry(signal, current_price):
        validated.append(signal)
    else:
        db.mark_cancelled(signal, reason="Gap/execution validation failed")

logger.info(f"Validated {len(validated)}/{len(pending)} signals")

# 4. Execute (no backfill)
wait_until_market_open()

for signal in validated:
    order_id = broker.submit_order(
        symbol=signal.symbol,
        side='BUY',
        qty=signal.shares,
        order_type='MARKET'
    )
    db.mark_executed(signal, order_id)

logger.info(f"Executed {len(validated)} orders")
# If under-allocated, tomorrow's scan will fill the gap
```

**Key:** No backfill logic. If 3/5 execute, accept it and move on.

---

## New Component: SignalPrioritizer

Even with Option B (no backfill), we need a **prioritizer** to rank signals when more are generated than can be executed:

```python
# src/serenity/portfolio/prioritizer.py (new)

class SignalPrioritizer:
    """Ranks signals by quality when portfolio can't accommodate all."""

    def __init__(self, config):
        self.earnings_lookback = config.get('earnings_lookback_days', 3)
        self.earnings_lookahead = config.get('earnings_lookahead_days', 3)

    def prioritize(self, signals: list[Signal],
                   portfolio_state: PortfolioState) -> list[Signal]:
        """
        Rank signals by quality score, filter earnings, dedup symbols.

        Returns: Ranked list (best first)
        """
        # 1. Score each signal
        scored = [(s, self._score(s)) for s in signals]

        # 2. Remove signals with earnings in window
        filtered = self._filter_earnings(scored)

        # 3. Dedup (if multiple strategies signal same symbol, pick best)
        deduped = self._dedup_symbols(filtered, portfolio_state)

        # 4. Sort by score (descending)
        deduped.sort(key=lambda x: x[1], reverse=True)

        # Return signals only (strip scores)
        return [s for s, score in deduped]

    def _score(self, signal: Signal) -> float:
        """
        Quality score: [0, 1] based on signal strength, R:R ratio, confluence.

        Formula: 0.4 × strength + 0.3 × RR_ratio + 0.3 × confluence
        """
        # Signal strength (enum value)
        strength = signal.strength.value if signal.strength else 0.5

        # Risk:Reward ratio (capped at 5:1)
        rr_ratio = (signal.target - signal.entry) / (signal.entry - signal.stop)
        rr_score = min(rr_ratio / 5.0, 1.0)

        # Confluence (number of indicators aligned)
        indicators_aligned = signal.metadata.get('indicators_aligned', [])
        confluence_score = min(len(indicators_aligned) / 5.0, 1.0)

        return 0.4 * strength + 0.3 * rr_score + 0.3 * confluence_score

    def _filter_earnings(self, scored: list) -> list:
        """Remove signals with earnings announcements in window."""
        # TODO: Integrate earnings calendar API (Alpaca, Alpha Vantage)
        # For now, pass through
        return scored

    def _dedup_symbols(self, scored: list, portfolio_state: PortfolioState) -> list:
        """
        If multiple strategies signal same symbol, pick highest quality.
        Also filter out symbols already in portfolio.
        """
        # Filter existing positions
        open_symbols = {pos.symbol for pos in portfolio_state.open_positions}
        scored = [(s, sc) for s, sc in scored if s.symbol not in open_symbols]

        # Dedup
        seen = {}
        for signal, score in scored:
            if signal.symbol in seen:
                # Keep higher-scored signal
                if score > seen[signal.symbol][1]:
                    seen[signal.symbol] = (signal, score)
            else:
                seen[signal.symbol] = (signal, score)

        return list(seen.values())
```

**This component is needed regardless of backfill choice** — it handles the "10 signals, 5 capacity" problem at Level 1.

---

## Summary

**Problem:** Two-stage validation can leave capacity unused if Level 2 rejects signals.

**Three options:**
- **Option A (Backfill):** Complex, optimal allocation, heavy morning executor
- **Option B (No Backfill):** Simple, some under-allocation, lightweight
- **Option C (Deferred):** Medium complexity, optimal allocation, heavy morning executor

**Decision:** Option B for Stage 1
- Simple (enables faster iteration)
- Under-allocation is temporary (tomorrow fills the gap)
- Daily inefficiency smooths out over weeks/months
- Backfill is premature optimization for $5k-$15k capital

**Upgrade trigger:** If data shows chronic under-utilization (<70%) and capital >$50k, implement Option A.

**Implementation:** No waitlist saved, no backfill logic, morning executor only does Level 2 validation.

---

## Related Decisions

- D-023: Two-step execution model (night scanner + morning executor)
- D-026: Signal allocation strategy (see decisions log)
