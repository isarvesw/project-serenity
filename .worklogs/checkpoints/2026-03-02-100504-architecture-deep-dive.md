# Checkpoint: Architecture Deep Dive & Fresh Start

**Date:** 2026-03-02 10:05
**Session:** Strategy archive + architectural Q&A + design documentation

---

## Summary

Archived all three learning-phase strategies, created comprehensive codebase walkthrough, and had deep architectural discussions about strategy lifecycle, execution models, validation phases, and operational workflows. Logged 12 new decisions (D-014 through D-025) covering validation pipeline, strategy iteration tiers, time horizons, stop methods, risk allocation, timeframes, universal rules, execution models, and corporate actions handling.

---

## What Changed

### Code Changes

**1. Archived learning-phase strategies**
- Moved 3 strategy implementations → `src/serenity/strategy/archive/`
- Moved 9 config files → `config/strategies/archive/`
- Moved 3 test files → `tests/strategy/archive/`
- Cleaned up `scripts/backtest_run.py` (emptied STRATEGY_CLASSES dict)
- Replaced `scripts/diagnose_strategy.py` with stub

**Result:** Framework intact, no active strategies, ready for fresh onboarding

### Documentation Created

**Architecture docs:**
1. `.worklogs/architecture/03-codebase-walkthrough.md` — Complete module-by-module guide (4,200 LOC mapped)
2. Updated terminology in architecture docs (background agent) — "Gates" → "Lab/Paper/Live Validation Phases"

**Design docs:**
1. `.worklogs/design/01-execution-timing-analysis.md` — When to execute orders (9:30 AM vs 10:00 AM vs later)
2. `.worklogs/design/02-corporate-actions-handling.md` — Split/merger handling for backtest vs live

### Decisions Logged (12 New)

**D-014:** Stage 1 validation pipeline (Backtest → Walk-Forward → Sensitivity, fixed params, 8-week cap)

**D-015:** Three tiers of strategy changes (Tier 1: param tuning, Tier 2: indicator swap, Tier 3: logic change = new strategy)

**D-016:** Terminology change (Gates → Lab/Paper/Live Validation Phases)

**D-017:** Data refresh strategy (download once, reuse for months, refresh quarterly, track staleness)

**D-018:** Time horizon is emergent (not explicit — defined by stop/target placement, not "hold for X days")

**D-019:** Stop loss methods (support multiple: ATR, indicator-based, support/resistance, percentage; start with ATR)

**D-020:** Risk per trade (R) is universal (1% for all strategies in Stage 1, per-strategy override deferred)

**D-021:** Timeframe is daily (default for Stage 1, weekly/monthly deferred until positional strategies need it)

**D-022:** Universal rules architecture (five-layer filter stack: universe → health check → strategies → signal pipeline → compliance → risk)

**D-023:** Two-step execution model (night scanner at 4:30 PM generates signals, morning executor at 9:25 AM validates + executes)

**D-024:** Execution timing is 9:30 AM (market open, matches backtest, track data to optimize later)

**D-025:** Corporate actions handling (adjusted prices for Lab, active checks for Paper/Live with 4-layer protection)

---

## Current State

### Codebase
- **Strategies:** 0 active (3 archived)
- **Framework:** Fully operational (base class, registry, backtest engine, risk engine, data pipeline)
- **Tests:** ~200 non-strategy tests (down from 303 total; ~103 strategy tests archived)
- **Config:** Empty `config/strategies/` (only archive/ subdir), all other configs intact

### Architecture Understanding
- Complete module map documented (30 modules, 4,200 LOC)
- Boilerplate vs real logic categorized
- Data flow and dependency graph mapped
- Test coverage breakdown by module

### Design Clarity
- Strategy lifecycle defined (Draft → Develop → Backtest → Walk-Forward → Sensitivity → iterate or archive)
- Validation phases clarified (Lab → Paper → Live, not "Gates")
- Execution model specified (two-step: scanner + executor)
- Corporate actions handling specified (passive for Lab, active for Paper/Live)
- Universal rules layering designed (5 layers, implementation deferred)

---

## Key Insights from Session

### 1. Strategy Lifecycle (Lab Validation)

```
Draft → Develop → Backtest → Walk-Forward → Sensitivity → [iterate or archive]
                     ↑______________|  (8-week cap on iteration)
```

**Three tiers of changes during iteration:**
- Tier 1: Parameter tuning (RSI 30-70 → 40-60) — acceptable, config change only
- Tier 2: Indicator swap (SMA → EMA) — last chance, code change
- Tier 3: Logic change (add new condition) — new strategy, archive original

**8-week rule:** If still iterating after 8 weeks, you're curve-fitting → archive and move on.

### 2. Time Horizon is Emergent, Not Explicit

Strategies don't say "hold for 10 days." Holding period emerges from stop/target placement:

| Strategy | Stop Distance | Target | Result |
|----------|--------------|--------|--------|
| Swing | 1.0-1.5 ATR | 2.0-3.0R | 5-15 days avg |
| Positional | 2.0-3.0 ATR | 3.0-5.0R | 30-60 days avg |

**Diagnostic:** If "swing" strategy averages 45-day holds, your stops are too wide → tune parameters.

### 3. Universal Rules — Five-Layer Filter Stack

```
Universe Filter (blacklist: AAPL, MSFT)
  ↓
System Health Check (circuit breakers: SPY -5%, VIX >40)
  ↓
Strategies (generate raw signals)
  ↓
Signal Pipeline (volume >1M, regime filters)
  ↓
Compliance Layer (no SHORT, sector limits)
  ↓
Risk Engine (sizing, heat, kill switches)
  ↓
Approved Orders
```

Each layer has single responsibility, independently testable, all config-driven.

### 4. Execution Model (Paper/Live)

**Two-step workflow:**

```
4:30 PM (Night Scanner):
  - Fetch today's EOD data
  - Run strategies → generate signals
  - Filter (signal pipeline, compliance, risk)
  - Save to database (DON'T submit to broker yet)

9:25 AM (Morning Executor):
  - Load pending signals
  - Validate (check gaps, corporate actions)
  - Cancel if conditions changed
  - Submit market orders at 9:30 AM
  - Fill within first 30 seconds
```

**Why:** Gap protection — can cancel if overnight move invalidates signal.

### 5. Corporate Actions (Splits/Mergers)

**Backtest (Lab):** Adjusted prices work automatically (yfinance handles retroactively)
**Live (Paper/Live):** Must actively check before executing (4 layers: entry validation, corporate action API checks, post-fill validation, universe filtering)

**Critical:** Signal says "buy at $400" but stock split overnight to $200 → entry validation catches 50% gap and cancels.

### 6. Data Management

- **Storage:** ~1.5 GB for 500 symbols × 20 years (negligible)
- **Universe:** Stage 1 uses static (S&P 500 as of today), Stage 2+ uses dynamic (point-in-time membership)
- **Refresh:** Download once, reuse for months, refresh quarterly for split adjustments
- **Sharing:** All three environments (Lab/Paper/Live) use same historical data, isolated portfolio/trades

---

## Operational Workflows Defined

### Lab (Backtest)

```
Anytime:
  - Load historical data (2005-2024) from local Parquet
  - Run backtest
  - Generate report + charts
  - No data fetching needed (use cached)
```

### Paper Trading (Daily)

```
4:30 PM: Run scanner
  - Fetch today's bar
  - Append to local storage
  - Generate signals → save to DB

9:25 AM next day: Run executor
  - Check corporate actions
  - Validate signals (gap checks)
  - Submit orders at 9:30 AM
  - Log fills
```

### Live Trading (Daily)

```
Same as Paper, but:
  - Requires --live flag + confirmation
  - Real broker, real money
  - Same code, different config
```

---

## What To Do Next

### Immediate (Before Next Session)

1. **Review decisions D-014 through D-025** — these define core architecture going forward
2. **Decide on first new strategy** — what hypothesis to test? Swing or positional?

### Next Session Options

**Option A: Start Fresh Strategy Development**
- Choose a hypothesis (e.g., "Buy breakouts above 52-week high with volume confirmation")
- Draft strategy config YAML
- Implement strategy class
- Enter Lab validation (Backtest → Walk-Forward → Sensitivity)

**Option B: Build Infrastructure for Paper Trading**
- Implement two-step execution model (scanner + executor scripts)
- Add corporate action checker module
- Wire signal pipeline into backtest engine
- Test with archived strategies before onboarding new ones

**Option C: Implement Environment Model (D-010)**
- Restructure config/ → base/ + environments/
- Add environment field to strategy configs
- Implement config overlay loader
- Enable Lab/Paper/Live separation

**Option D: Continue Architectural Deep Dives**
- Portfolio-level analytics (cross-strategy correlation, portfolio metrics)
- Walk-forward optimization (parameter tuning per window)
- Monte Carlo simulation (bootstrap trade sequences)

**Recommendation:** Option A (fresh strategy) — validates all the architecture decisions we made today with real implementation. Option B/C are infrastructure (can do later when actually needed).

---

## Files Modified

**Code:**
- `scripts/backtest_run.py` — removed strategy imports, emptied STRATEGY_CLASSES dict
- `scripts/diagnose_strategy.py` — replaced with stub

**Docs:**
- `.worklogs/00-project-overview.md` — updated latest checkpoint pointer and current status
- `.worklogs/01-decisions-log.md` — added D-014 through D-025 (12 decisions)
- `.worklogs/architecture/02-environment-model.md` — terminology updated (background agent)
- `.worklogs/architecture/03-codebase-walkthrough.md` — created (complete module map)
- `.worklogs/design/01-execution-timing-analysis.md` — created
- `.worklogs/design/02-corporate-actions-handling.md` — created

**Archived:**
- `src/serenity/strategy/archive/` — 3 strategy files
- `config/strategies/archive/` — 9 config files
- `tests/strategy/archive/` — 3 test files

---

## Questions Answered This Session

1. ✅ What's the strategy lifecycle in Lab? (Draft → Backtest → Walk-Forward → Sensitivity)
2. ✅ What's walk-forward vs roll-forward? (Same thing — rolling IS/OOS windows)
3. ✅ How often to run the system operationally? (Once daily at 4:30 PM)
4. ✅ When are trades placed? (Signals at 4:30 PM, orders at 9:30 AM next day)
5. ✅ How to handle execution gaps? (Entry validation + corporate action checks)
6. ✅ Why execute at 9:30 AM not 10:00 AM? (Matches backtest, minimal drift, track data first)
7. ✅ Are Bollinger Bands/Ichimoku strategies or indicators? (Indicators used to build strategies)
8. ✅ How to layer universal rules? (Five-layer filter stack: universe → health → strategies → signals → compliance → risk)
9. ✅ How much storage for historical data? (~1.5 GB for 500 symbols × 20 years)
10. ✅ Static vs dynamic universe? (Stage 1: static, Stage 2+: dynamic point-in-time)
11. ✅ How are splits/mergers handled? (Backtest: auto-adjusted prices, Live: active checks required)
12. ✅ Can all environments share data? (Yes — same historical data, isolated portfolio/trades)

---

## Session Statistics

- **Duration:** ~2.5 hours
- **Decisions logged:** 12 (D-014 through D-025)
- **Design docs created:** 2 (execution timing, corporate actions)
- **Architecture docs created:** 1 (codebase walkthrough)
- **Code archived:** 3 strategies + 9 configs + 3 tests
- **Lines documented:** ~4,200 LOC mapped in walkthrough

---

## Notes

- Background agent successfully updated terminology across architecture docs (Gates → Validation Phases)
- User asked excellent probing questions that exposed gaps in initial explanations (e.g., corporate actions in live trading, execution timing rationale)
- Architecture is now well-defined — ready to onboard first new strategy with confidence
- All major operational concerns addressed (data management, execution timing, gap protection, universal rules)
