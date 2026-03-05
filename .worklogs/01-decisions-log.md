# Decisions Log

Numbered decisions with rationale and status.

**Legend:**
- `CONFIRMED` - Active decision, currently in use
- `SUPERSEDED` - Replaced by a newer decision (reference provided)
- `FLAGGED` - Under review, may need revision
- `ABANDONED` - Tried and discarded (explanation provided)

---

## D-001: Python 3.11+ with uv package manager
**Date:** 2026-02-14 (inferred)
**Status:** CONFIRMED
**Context:** Need modern Python with fast, reliable dependency management
**Decision:** Use Python 3.11+ (currently 3.13.5) with uv for package management
**Rationale:**
- uv is 10-100x faster than pip/poetry
- Lock file support for reproducibility
- Native PEP 621 pyproject.toml support
- No need for separate virtual env management

**Trace:** pyproject.toml uses uv.lock

---

## D-002: yfinance as first data provider
**Date:** 2026-02-14 (inferred)
**Status:** CONFIRMED
**Context:** Stage 1 requires free/cheap data for US equities
**Decision:** Implement yfinance as first DataProvider, with abstract interface for future providers
**Rationale:**
- Free tier sufficient for Stage 1
- Covers S&P 500 universe
- Provides adjusted OHLCV data
- Abstract interface allows Alpaca/Polygon later

**Trade-offs:**
- Rate limits require backoff logic (implemented)
- Data quality varies (mitigated by 6-check cleaning pipeline)

**Trace:** `src/serenity/data/providers/yfinance_provider.py`

---

## D-003: SQLite + Parquet dual storage
**Date:** 2026-02-14 (inferred)
**Status:** CONFIRMED
**Context:** Need efficient storage for OHLCV data and metadata
**Decision:**
- Parquet for OHLCV bars (one file per symbol)
- SQLite for metadata, trades, positions, snapshots

**Rationale:**
- Parquet: columnar, compressed, fast reads for backtesting
- SQLite: ACID, queryable, perfect for metadata
- No need for PostgreSQL until multi-user/cloud deployment

**Trace:** `src/serenity/data/storage.py`

---

## D-004: Config-driven architecture
**Date:** 2026-02-14 (inferred)
**Status:** CONFIRMED
**Context:** Thesis parameters must be changeable without code edits
**Decision:** All thresholds, parameters, rules in YAML configs; code reads config via dependency injection
**Rationale:**
- Easy to tune parameters
- Different configs for different stages (Stage 1 vs Stage 2)
- Testable: can inject mock configs
- Auditability: git tracks config changes

**Trace:** `config/` directory, `src/serenity/config/`

---

## D-005: Event-driven backtest engine
**Date:** 2026-02-15 (inferred)
**Status:** CONFIRMED
**Context:** Need backtest loop that mirrors live trading flow
**Decision:** Event-driven loop processing one date at a time:
1. Check exits
2. Fill pending orders
3. Generate signals
4. Risk evaluation
5. Record snapshots

**Rationale:**
- Same logic for backtest and live (only fill mechanism changes)
- No look-ahead bias
- Easy to debug (step through dates)

**Trade-offs:**
- Slower than vectorized backtests (acceptable for Stage 1 scale)

**Trace:** `src/serenity/backtest/engine.py`

---

## D-006: Stocks-only for Phase 1
**Date:** 2026-02-15 (inferred)
**Status:** CONFIRMED
**Context:** Options add complexity; Stage 1 is learning phase
**Decision:** `instrument_mode: stocks_only` in all Phase 1 strategy configs; models include options fields for forward compatibility
**Rationale:**
- Simpler risk management
- Learn system with lower complexity
- Models designed for future options support

**Trace:** `config/strategies/swing_trend.yaml`, core models

---

## D-007: R-based position sizing with heat cap
**Date:** 2026-02-15 (inferred)
**Status:** CONFIRMED
**Context:** Need consistent risk management across strategies
**Decision:**
- 1% risk per trade (R)
- Max 5R total portfolio heat
- Drawdown throttle reduces R and heat cap

**Rationale:**
- Aligns with thesis (see `docs/thesis/04_RISK_MANAGEMENT.md`)
- Prevents over-concentration
- Automatic risk reduction in drawdowns

**Trace:** `config/risk.yaml`, `src/serenity/risk/engine.py`

---

## D-008: pandas-ta for technical indicators
**Date:** 2026-02-15 (inferred)
**Status:** CONFIRMED
**Context:** Need reliable TA library for SwingTrend strategy
**Decision:** Use pandas-ta via DataFrame accessor pattern
**Rationale:**
- Pure Python, easy to install
- Good coverage of indicators (SMA, RSI, ATR)
- Pandas-native interface

**Alternative considered:** ta-lib (requires C compilation, harder install)

**Trace:** `src/serenity/strategy/swing_trend.py`

---

## D-009: Worklogs as living knowledge base
**Date:** 2026-02-16
**Status:** CONFIRMED
**Context:** Previous sessions lacked structured knowledge capture; need to track decisions and progress
**Decision:** Implement worklogs structure per CLAUDE.md:
- `00-project-overview.md` - entry point
- `01-decisions-log.md` - this file
- `checkpoints/` - session snapshots
- Subdirs for plans, architecture, design, spikes, questions

**Rationale:**
- Prevents context loss between sessions
- Documents decision rationale for future review
- Enables effective handoffs and resumption

**Trace:** `.worklogs/` directory structure

---

## D-010: Three-Environment Promotion Model (Lab → Paper → Live)
**Date:** 2026-03-01
**Status:** CONFIRMED
**Context:** System needs clear separation between experimentation and real-money trading. Must prevent accidental live execution. Must support future cloud deployment.
**Decision:** Three distinct environments with a promotion path:
- **Lab**: Draft, backtest, walk-forward. Local only. Relaxed risk, virtual account. Free to tweak.
- **Paper**: Dry run with real data, simulated broker fills. Risk params frozen (must match live). Can move to cloud later.
- **Live**: Real money. Explicit `--live` flag + confirmation required. Never the default. Can move to cloud later.

Key rules:
- Promotion is a config change, not a code change
- Shared market data across environments, isolated portfolio/risk state
- Config overlay model: `config/base/` + `config/environments/{env}.yaml`
- Strategy YAML carries `environment` field tracking current stage

**Rationale:**
- Safety: impossible to accidentally execute live
- Simplicity: same strategy code runs in all environments
- Cloud-ready: overlay model naturally supports `paper-cloud.yaml`, `live-cloud.yaml` later
- Aligns with thesis tech stack migration plan (SQLite→PostgreSQL, cron→Prefect)

**Alternative(s) considered:**
- Separate config directories per mode (rejected: duplicates strategy definitions)
- Mode flag per strategy without overlay (rejected: doesn't handle environment-wide settings like broker/account)
- Lab/Live only without Paper (rejected: need intermediate validation step)

**Trace:** `questions/Q-005-live-vs-lab-mode-design.md`, `architecture/02-environment-model.md`

---

## D-011: Strategy Scaffold + Auto-Discovery
**Date:** 2026-03-01
**Status:** CONFIRMED
**Context:** With 5-8 strategies planned, need a consistent onboarding workflow. Manual registration in STRATEGY_CLASSES is error-prone.
**Decision:**
- Scaffold script (`scripts/new_strategy.py`) generates strategy file, config YAML, and test boilerplate
- Auto-discovery replaces manual STRATEGY_CLASSES dict — registry scans strategy module
- Config YAML serves as "form to fill" for strategy parameters

**Rationale:**
- Consistent structure across all strategies
- No forgotten registrations
- Config-as-form model lets user focus on parameters, not plumbing

**Alternative(s) considered:**
- Manual coding (current approach) — works but doesn't scale, easy to miss registration
- Config-first without scaffold — still requires manual file creation

**Trace:** `questions/Q-005-live-vs-lab-mode-design.md`, `architecture/02-environment-model.md`

---

## D-012: Cloud-Ready Architecture Constraints
**Date:** 2026-03-01
**Status:** CONFIRMED
**Context:** Paper and Live environments may move to cloud in future. Architecture must not block this.
**Decision:** Preserve these constraints in all current code:
1. No hardcoded local paths — all paths via config
2. DataProvider abstraction for storage backends
3. Broker interface designed as abstract (local/cloud implement same interface)
4. Stateless engine design — reads config + data, produces results, no local-only state

**Rationale:**
- Zero rework when migrating to cloud
- Aligns with thesis tech stack plan (SQLite→PostgreSQL, cron→Airflow/Prefect)
- Overlay config model handles infrastructure differences naturally

**Trace:** `questions/Q-005-live-vs-lab-mode-design.md`, `architecture/02-environment-model.md`

---

## D-013: Archive Learning-Phase Strategies
**Date:** 2026-03-01
**Status:** CONFIRMED
**Context:** SwingTrend, Breakout, and MeanReversion were built during the learning phase with experimental parameters. User wants to start fresh — onboarding strategies one at a time with well-chosen parameters.
**Decision:** Move all 3 strategy implementations, 9 config files, and 3 test files into `archive/` subdirectories. Keep the framework (base class, registry, backtest engine) intact and ready.
**Rationale:**
- Preserves learning-phase work for reference without cluttering active codebase
- Clean slate for deliberate strategy onboarding
- Framework remains fully operational — zero rework needed
- Archive is invisible to config loader (only globs `*.yaml`, not recursive)

**Alternative(s) considered:**
- Delete strategies entirely (rejected: learning-phase code has reference value)
- Keep strategies but disable in config (rejected: clutters active config, confusing)

**Trace:** `src/serenity/strategy/archive/`, `config/strategies/archive/`, `tests/strategy/archive/`

---

## D-014: Stage 1 Validation Pipeline — Fixed-Param Backtest → Walk-Forward → Sensitivity
**Date:** 2026-03-01
**Status:** CONFIRMED
**Context:** Need a clear, standard validation pipeline for strategies before promotion out of Lab. Multiple backtesting methodologies exist — need to pick one appropriate for Stage 1.
**Decision:** Three-step validation in Lab (all with fixed parameters):
1. **Backtest (Gate 1):** Full historical run (5+ years, multiple regimes). Pass criteria per thesis: >0.2R expectancy, >1.3 PF, <25% DD, >100 trades, positive in 2/3 regimes.
2. **Walk-forward (Gate 2):** Rolling IS/OOS windows with fixed params (2yr IS, 1yr OOS, 6mo step). OOS must hold at 50-70% of IS. Catches overfitting.
3. **Sensitivity analysis:** Vary parameters ±20%. If performance collapses, strategy is curve-fit.

8-week cap on this loop per strategy (per thesis anti-curve-fitting rule). Fail = simplify or archive.

**Rationale:**
- Fixed-param approach is simplest and avoids the over-optimization trap of walk-forward optimization
- Rolling (not anchored) windows ensure strategy works in recent regimes, not just averaged across all history
- Sensitivity check is cheap insurance against fragile parameters
- Matches thesis Gates 1 & 2 exactly

**Alternative(s) considered:**
- Walk-forward optimization (optimize params per IS window): rejected for Stage 1 — adds complexity, easy to over-optimize
- Anchored walk-forward (IS grows from start): rejected — old regimes dilute recent signal
- Monte Carlo / bootstrap simulation: deferred to later — nice-to-have for stress testing the distribution of outcomes, not needed for initial validation
- Combinatorial purged cross-validation (López de Prado): overkill for Stage 1

**Trace:** `docs/thesis/07_VALIDATION_DEPLOYMENT.md` (Gates 1-2), `src/serenity/backtest/walk_forward.py`, `config/backtest.yaml` (window sizes)

---

## D-015: Three Tiers of Strategy Changes — Parameter Tuning vs Indicator Swap vs Logic Change
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** During Lab iteration (Draft → Backtest → Walk-forward loop), strategies may need adjustments. Need clear boundaries between "tuning" (acceptable) and "changing the hypothesis" (new strategy). This guides when to keep iterating vs when to archive.
**Decision:** Three tiers of changes, each with different implications:

**Tier 1: Parameter Tuning** — Same hypothesis, different calibration
- Examples: RSI 30-70 → 40-60, MA period 50 → 100, ATR multiple 1.2 → 1.5, target 2.5R → 2.0R
- Impact: Config change only (update YAML)
- Verdict: Expected and acceptable during iteration
- Counts toward: 8-week iteration cap

**Tier 2: Indicator Swap** — Same hypothesis, different measurement
- Examples: SMA → EMA, RSI → Stochastic, Bollinger Bands → Keltner Channels
- Impact: Code change + config update
- Verdict: Valid iteration, but this is your "last chance" — if this doesn't work, hypothesis is weak
- Counts toward: 8-week iteration cap (heavily)

**Tier 3: Logic Change** — Different hypothesis
- Examples: Add/remove entry conditions, change from mean-reversion to momentum, add volume filter when none existed
- Impact: New strategy (re-draft from scratch)
- Verdict: Archive the original, start fresh with a new strategy name
- Does NOT count: This is a new strategy, reset the clock

**8-Week Cap Rule:** If you're still iterating after 8 weeks (Tier 1 or Tier 2 changes), you're curve-fitting. Archive and move on.

**Anti-pattern (from thesis):** "If the core hypothesis is wrong, adding filters won't fix it." Don't bolt complexity onto a failing strategy. Simplify or discard.

**Rationale:**
- Clear boundaries prevent the slippery slope: tune → swap → add filter → add filter → Frankenstein
- Tier 1 is calibration (expected). Tier 2 is rescue attempt (one shot). Tier 3 means the idea failed.
- Time cap enforces discipline: if you can't validate in 8 weeks, the edge probably doesn't exist

**Trace:** `docs/thesis/07_VALIDATION_DEPLOYMENT.md` (Gate 1 anti-curve-fitting rule), `config/strategies/*.yaml` (parameter values), `src/serenity/strategy/*.py` (entry logic)

---

## D-016: Strategy Lifecycle Terminology — Lab/Paper/Live Validation Phases (Not "Gates")
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** Thesis doc 07 uses "Gate 1, Gate 2, Gate 3..." terminology for validation phases. This is unclear — "Gate 1" doesn't communicate what the phase is. Need clearer, more intuitive terminology.
**Decision:** Use environment-grouped validation phases:

**Lab Validation** (all with fixed parameters):
- Backtest: Full historical run (5+ years, multiple regimes)
- Walk-Forward: Rolling IS/OOS windows (2yr IS, 1yr OOS, 6mo step)
- Sensitivity Analysis: Vary parameters ±20%, check robustness

**Paper Validation:**
- Paper Trading: 1-3 months minimum, real-time execution with simulated fills

**Live Deployment:**
- Small Live Capital: $1k-$3k per strategy, 3-6 months minimum
- Controlled Scale-Up: Gradual increase (25% steps) based on sample size and metric stability

**Rationale:**
- Phase names are self-documenting ("Backtest" is clearer than "Gate 1")
- Grouping by environment (Lab/Paper/Live) maps to the three runtime contexts
- Aligns with D-010 environment model and thesis validation pipeline
- Easier to reference in conversation and documentation

**Migration:** "Gate N" references in thesis docs remain as-is (original document), but all new docs, code comments, and worklogs use the new terminology.

**Trace:** `docs/thesis/07_VALIDATION_DEPLOYMENT.md` (original Gates 1-5), `.worklogs/architecture/02-environment-model.md`, this decision

---

## D-017: Data Refresh Strategy — Download Once, Refresh Quarterly, Track Staleness
**Date:** 2026-03-02
**Status:** CONFIRMED (implementation deferred)
**Context:** Lab validation uses 10-20 years of historical data for backtesting. yfinance is free but rate-limited. Corporate actions (splits, dividends) retroactively adjust historical prices. Need a strategy for when to download vs when to reuse cached data.
**Decision:**

**Download strategy:**
- Initial bulk download: 10-20 years for entire universe (once per symbol)
- Stored locally in Parquet (data/clean/daily/{SYMBOL}.parquet)
- All backtests use local data by default (zero API cost, instant runs)
- Periodic refresh: quarterly or before promoting strategy to Paper Validation

**Refresh triggers:**
- Quarterly: capture corporate actions (splits, dividends, mergers)
- Before Paper promotion: ensure data is current for live validation
- Manual: when data quality issues discovered
- Append mode: fetch only recent bars (last 30-90 days) for faster updates

**Staleness tracking (to be implemented):**
- Track `last_bulk_fetch_date` per universe in metadata table
- Track `last_append_date` per symbol in metadata table
- CLI helper: `python scripts/data_status.py` shows staleness report:
  ```
  Data Freshness Report
  =====================
  Last bulk fetch: 2026-01-15 (47 days ago)
  Last append:     2026-03-01 (1 day ago)

  Recommendation: Data is 47 days old. Consider quarterly refresh for corporate actions.

  Symbols: 500 total
    - Fresh (< 30 days):     498
    - Stale (30-90 days):    2 (AAPL, MSFT)
    - Very stale (> 90 days): 0

  Actions:
    [1] Append recent data (fast - 30 days per symbol)
    [2] Full refresh (slow - redownload all history)
  ```

**Rationale:**
- Download once = fast backtests, zero recurring API cost with yfinance
- Quarterly refresh captures corporate actions (critical for accurate adjusted prices)
- Staleness tracking prevents using outdated data without realizing it
- Append mode (fetch recent only) is faster than full redownload for routine updates

**Implementation deferred to:** Phase 2 or when data staleness becomes a problem in practice

**Trace:** `src/serenity/data/storage.py` (metadata table already tracks `last_updated`), `scripts/ingest_data.py` (current ingest logic), future `scripts/data_status.py` (staleness report)

---

## D-018: Time Horizon is Emergent, Not Explicit — Defined by Stop/Target Placement
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** Need clarity on how swing vs positional strategies differ. Should strategies have explicit "hold for X days" rules, or does holding period emerge from stop/target logic?
**Decision:** Time horizon is an **emergent property**, not an explicit parameter. Strategies never say "close after 10 days." Instead:

**How it works:**
- Strategy sets: entry price, stop price, target price, trailing rules
- Backtest engine checks exits every day: if price <= stop → close, if price >= target → close
- Trade closes when stop/target/trailing triggers
- Holding period emerges as the average across all trades

**What defines time horizon:**

| Strategy Type | Stop Distance | Target | Result |
|--------------|---------------|--------|--------|
| **Swing** | 1.0-1.5 ATR | 2.0-3.0R | Avg 5-15 days (tight stops = hit quickly) |
| **Positional** | 2.0-3.0 ATR | 3.0-5.0R | Avg 30-60 days (wide stops = survives noise longer) |

**Diagnostic:** If backtest shows avg holding = 45 days but strategy is labeled "swing," the stops/targets are calibrated wrong. Tune parameters (Tier 1 change).

**Exception:** Time-based exit (`max_holding_days: 30`) is valid but rare — only for special cases (e.g., "close before earnings"). Thesis uses price-based exits only.

**Rationale:**
- Market decides when exits trigger, not arbitrary time limits
- Stop/target placement encodes the strategy's hypothesis about how quickly the edge plays out
- Holding period consistency across backtests validates that parameters match intended time horizon

**Trace:** `src/serenity/backtest/engine.py` (exit checks), `config/strategies/*.yaml` (stop_rules, exit_rules)

---

## D-019: Stop Loss Methods — Support Multiple, Start with ATR
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** All three archived strategies use ATR-based stops. But are there valid alternatives? Should strategies be able to use indicator-based stops (e.g., "below 50 MA") or support/resistance stops?
**Decision:** The system should support **multiple stop methods**, chosen per strategy via config. Start with ATR (current implementation), add others as strategies require them.

**Valid stop methods:**

| Method | Config Example | When to Use |
|--------|---------------|-------------|
| **ATR-based** | `method: atr_multiple`, `atr_multiple: 1.2` | Default — volatility-adaptive, works for most strategies |
| **Indicator-based** | `method: indicator`, `indicator: sma`, `period: 200` | Trend-following — exit when trend breaks (e.g., "below 200 MA") |
| **Support/resistance** | `method: support_level`, `lookback: 20` | Breakout strategies — stop at structure (e.g., "20-day low") |
| **Percentage** | `method: percentage`, `percent: 0.05` | Simple fixed % — ignores volatility (use sparingly) |
| **Fixed dollar** | `method: fixed`, `amount: 2.0` | Options, low-priced stocks |

**Implementation approach:**
- Strategy base class provides `_calculate_stop(method, config, bar_data)` helper
- Each strategy's code reads `stop_rules.method` from config and delegates to appropriate logic
- Start with ATR (already implemented in archived strategies)
- Add indicator-based and support/resistance methods when first strategy needs them

**Rationale:**
- ATR adapts to volatility (calm = tighter stops, volatile = wider stops) — best default
- Indicator-based stops (e.g., MA) are valid for trend strategies that want to ride until trend breaks
- Support/resistance stops respect market structure for breakout strategies
- One stop method per strategy (don't mix multiple methods in same strategy — adds complexity)

**Trace:** `config/strategies/*.yaml` (stop_rules.method field), `src/serenity/strategy/base.py` (future `_calculate_stop()` helper)

---

## D-020: Risk Per Trade (R) — Universal 1% Default, Per-Strategy Override Deferred
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** R (risk per trade) currently lives in `config/risk.yaml` at 1% and applies universally to all strategies. Question: should swing strategies use different R than positional strategies, since time horizon differs?
**Decision:** Start with **universal R = 1%** for all stock strategies. Per-strategy R override is deferred to later stages if needed.

**Key clarification:** R does NOT directly control time horizon. R controls **position size**:
```
Position size = (Equity × R) / (Entry - Stop)
```

Time horizon is controlled by **stop distance** (ATR multiple) and **target distance** (R-multiple), not R itself.

**Example:**
- Swing strategy: 1.2 ATR stop, 2.5R target, 1% R → buys more shares, hits target in 5-15 days
- Positional strategy: 2.5 ATR stop, 4.0R target, 1% R → buys fewer shares, hits target in 30-60 days

Both risk 1% per trade, but holding periods differ because stop/target placement differs.

**Why universal R:**
1. Fair comparison: every strategy gets same capital allocation per trade
2. Portfolio heat tracking: "5R max heat" = 5 concurrent positions regardless of which strategies
3. Risk parity: no single strategy can over-allocate and blow up account
4. Simpler: no need to track different R units per strategy

**When per-strategy R makes sense (deferred):**
- Higher-confidence strategies (60%+ win rate) might warrant 1.5% R
- Experimental strategies might start at 0.5% R until proven
- Options strategies use 0.5% R (per thesis) while stocks use 1%

**If implemented later:**
```yaml
# config/risk.yaml (base)
r_percent: 0.01  # default 1%

# config/strategies/swing_trend.yaml (override)
risk_override:
  r_percent: 0.015  # 1.5% for this strategy only
```

**Caveat:** Per-strategy R complicates heat tracking ("is 3R + 2R = 5R if they're different R values?"). Keep universal for Stage 1.

**Rationale:**
- Universal R is simpler and aligns with thesis (portfolio-level risk management, not strategy-level)
- R doesn't control time horizon (common misconception) — stop distance does
- Per-strategy R is a future optimization, not a Stage 1 requirement

**Trace:** `config/risk.yaml` (r_percent: 0.01), `src/serenity/risk/position_sizer.py`, `src/serenity/risk/engine.py` (heat tracking)

---

## D-021: Timeframe — Daily Default, Weekly/Monthly When Needed
**Date:** 2026-03-02
**Status:** CONFIRMED (weekly/monthly implementation deferred)
**Context:** All current strategies use daily candles. But positional strategies that hold for months might benefit from weekly/monthly bars (less noise, smoother signals). Should strategies declare their preferred timeframe?
**Decision:** **Daily bars are the default** for Stage 1. Add weekly/monthly timeframe support when building positional strategies that actually need it.

**Why daily is default:**
- More data points: 252 bars/year (daily) vs 52 (weekly) vs 12 (monthly) → larger backtest sample
- Flexible: can always aggregate daily → weekly/monthly
- Swing strategies need daily granularity for entry/exit timing
- Architecture already supports daily (yfinance provider, backtest engine, all tests)

**When to add weekly/monthly:**
- Building a positional strategy that holds 30-60+ days
- Indicators on weekly bars reduce noise (e.g., 50-week MA smoother than 50-day MA)
- Strategy hypothesis is based on weekly/monthly patterns

**How it would work (future):**
```yaml
# config/strategies/positional_trend.yaml
name: positional_trend
timeframe: weekly  # daily (default), weekly, monthly
```

**Implementation approach:**
1. DataService always fetches daily bars (storage layer stays daily)
2. Strategy declares `timeframe: weekly` in config
3. BacktestEngine resamples daily → weekly before passing to strategy
4. Strategy computes indicators on weekly bars, emits signals on weekly close
5. Backtest engine still checks exits **daily** (intra-week price movement can hit stops)

**Trade-offs:**
- Weekly strategies generate fewer signals: 52/year vs 252/year
- Need longer backtest period (10-20 years) to get enough sample size (>100 trades)
- More complex: engine must handle mixed timeframes (strategy on weekly, exit checks on daily)

**Stage 1 approach:** All strategies use daily. Add weekly/monthly support when first positional strategy actually requires it. Don't prematurely build complexity.

**Rationale:**
- Daily is sufficient for swing strategies (Stage 1 focus)
- Weekly/monthly adds complexity (resampling, exit timing logic) without immediate benefit
- Defer until a real strategy needs it (YAGNI principle)

**Trace:** `src/serenity/data/providers/yfinance_provider.py` (fetches daily), `src/serenity/backtest/engine.py` (daily loop), future config field: `StrategyConfig.timeframe`

---

## D-022: Universal Rules Architecture — Five-Layer Filter Stack
**Date:** 2026-03-02
**Status:** CONFIRMED (implementation deferred to when needed)
**Context:** Need system-wide rules that apply across ALL strategies, not per-strategy logic. Examples: symbol blacklist (insider trading policy), circuit breakers (halt on market crash), universal pre-conditions (volume requirements), compliance constraints (no short positions). Where do these fit in the architecture?
**Decision:** Five-layer filter stack applied sequentially before orders are placed:

```
Universe Filter (symbol-level) → blacklist/whitelist
  ↓
System Health Check (per-day) → circuit breakers
  ↓
Strategies (per-symbol) → generate raw signals
  ↓
Signal Pipeline (per-signal) → universal pre-conditions
  ↓
Compliance Layer (per-signal) → regulatory/policy constraints
  ↓
Risk Engine (per-signal) → existing 6-step pipeline
  ↓
Approved Orders
```

### Layer 1: Universe Filter (already exists, needs extension)

**Purpose:** Filter symbols before strategies see them
**Module:** `src/serenity/universe/builder.py`
**Config:** `config/universes/*.yaml`

```yaml
# config/universes/swing_universe.yaml
blacklist:
  - AAPL  # Employment insider policy
  - MSFT  # Employment insider policy
whitelist: null  # If set, ONLY these symbols allowed
```

**When applied:** During universe construction (before backtest loop starts)

### Layer 2: System Health Check (new)

**Purpose:** Circuit breakers that halt ALL trading for the day
**Module:** `src/serenity/system/health_check.py` (new)
**Config:** `config/system.yaml` (new)

```yaml
# config/system.yaml
circuit_breakers:
  spy_daily_drop_percent: 5.0   # Halt if SPY drops >5%
  vix_max: 40.0                 # Halt if VIX >40
  require_market_open: true     # Halt if market closed (live only)
```

**When applied:** Every day, before strategies run. If any breaker triggers, skip the entire day (no signals generated).

### Layer 3: Strategies (existing)

**Purpose:** Generate signals based on strategy-specific logic
**Module:** `src/serenity/strategy/*.py`
**Output:** Raw signals (not yet filtered)

### Layer 4: Signal Pipeline (exists, needs wiring)

**Purpose:** Universal pre-conditions that apply to ALL signals from ALL strategies
**Module:** `src/serenity/signals/filters.py` (exists, not wired into backtest engine yet)
**Config:** `config/signals.yaml` (new)

```yaml
# config/signals.yaml
filters:
  - name: volume_filter
    min_volume: 1_000_000  # All signals need 1M+ daily volume

  - name: regime_filter
    block_long_in_bear: true
    block_short_in_bull: true

  - name: volatility_filter
    vix_max: 30  # No trades when VIX >30
```

**When applied:** After strategies generate signals, before compliance layer

### Layer 5: Compliance Layer (new)

**Purpose:** Regulatory/policy constraints (insider trading, direction limits, sector concentration)
**Module:** `src/serenity/compliance/rules.py` (new)
**Config:** `config/compliance.yaml` (new)

```yaml
# config/compliance.yaml
blacklist:
  - AAPL  # Redundant with universe filter, but double-check at signal level
  - MSFT
allowed_directions:
  - LONG  # No SHORT positions (regulatory constraint)
sector_limits:
  Technology: 2  # Max 2 open positions in Tech sector
  Financials: 2
```

**When applied:** After signal pipeline, before risk engine

**Why separate from universe blacklist?** Defense in depth — universe filter catches at data level, compliance layer is final check at signal level (e.g., a new blacklist symbol added mid-day).

### Layer 6: Risk Engine (existing)

**Purpose:** Position sizing, heat cap, cluster limits, kill switches (per D-007)
**Module:** `src/serenity/risk/engine.py` (existing 6-step pipeline)
**Config:** `config/risk.yaml`

**When applied:** Final gate before orders created

### Integration Flow (BacktestEngine)

```python
# Startup
universe = UniverseBuilder.build(config)  # Layer 1: blacklist applied
health_check = SystemHealthCheck(config)
signal_pipeline = SignalPipeline(config)
compliance_layer = ComplianceLayer(config)
risk_engine = RiskEngine(config)

# Daily loop
for date in trading_days:
    # Layer 2: System health check
    is_safe, reason = health_check.check(data, date)
    if not is_safe:
        logger.warning(f"{date}: Trading halted - {reason}")
        continue  # Skip entire day

    # Layer 3: Strategies generate signals
    raw_signals = []
    for strategy in strategies:
        raw_signals.extend(strategy.compute_signals(data, date))

    # Layer 4: Signal pipeline (universal pre-conditions)
    filtered_signals = signal_pipeline.filter(raw_signals, market_context)

    # Layer 5: Compliance layer
    compliant_signals = []
    for signal in filtered_signals:
        is_compliant, reason = compliance_layer.check(signal)
        if is_compliant:
            compliant_signals.append(signal)
        else:
            logger.info(f"Signal rejected (compliance): {reason}")

    # Layer 6: Risk engine (existing)
    for signal in compliant_signals:
        decision = risk_engine.evaluate(signal)
        if decision.approved:
            create_order(signal, decision.shares)
```

**Rationale:**
- **Separation of concerns:** Each layer has a single responsibility (symbol filtering, system health, universal conditions, compliance, risk)
- **Defense in depth:** Multiple layers catch violations (blacklist at universe + compliance layer)
- **Configurability:** All rules in YAML, no code changes to add new constraints
- **Testability:** Each layer is independently testable
- **Composability:** Can enable/disable layers per environment (e.g., compliance layer disabled in Lab, enabled in Paper/Live)

**Implementation priority:**
1. **Now:** Universe blacklist extension (simple, high value for insider policy)
2. **Before Paper:** Compliance layer (regulatory requirements for live trading)
3. **Before Paper:** System health check (circuit breakers for live trading safety)
4. **Before Paper:** Wire signal pipeline into backtest engine (already exists, just not called)

**Alternative(s) considered:**
- Single monolithic "filter everything" function: rejected — too complex, hard to test, no separation of concerns
- Per-strategy filters: rejected — violates DRY principle, universal rules would be duplicated across strategies
- Filters in risk engine: rejected — risk engine is about position sizing and portfolio heat, not symbol blacklist or compliance

**Trace:** `src/serenity/universe/builder.py` (Layer 1 - extends existing), `src/serenity/system/health_check.py` (Layer 2 - new), `src/serenity/signals/filters.py` (Layer 4 - exists, needs wiring), `src/serenity/compliance/rules.py` (Layer 5 - new), `src/serenity/risk/engine.py` (Layer 6 - existing)

---

## D-023: Two-Step Execution Model — Night Scanner + Morning Validator/Executor
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** For Paper/Live trading, need to decide when and how to execute signals. Two competing models: (1) Submit MOO orders at night (no control at execution), (2) Hold signals internally, validate in morning, then execute. Gap protection requires validation before execution.
**Decision:** Use **two-step conditional execution model** with night scanner and morning validator/executor.

**Two-step workflow:**

### Step 1: Night Scanner (4:30 PM after close)

```python
# scripts/paper_run_scanner.py (runs at 4:30 PM)

1. Fetch today's EOD data, append to local storage
2. Run all strategies → generate raw signals
3. Filter through signal pipeline (regime, volatility, volume)
4. Filter through compliance layer (blacklist, direction constraints)
5. Evaluate through risk engine (sizing, heat, kill switches)
6. Save approved signals to database (DON'T submit to broker yet)
7. Log: "Generated N pending signals for tomorrow"
```

**Output:** Pending signals stored locally (not yet submitted to broker)

### Step 2: Morning Validator/Executor (9:25-9:30 AM)

```python
# scripts/paper_run_executor.py (runs at 9:25 AM)

1. Load yesterday's pending signals from database
2. For each signal:
   - Get current pre-market or opening quote
   - Validate entry conditions still hold
   - Check gap tolerance (cancel if >3% deviation)
   - Check price vs stop (cancel if open < stop)
3. Wait until market opens (9:30:00 AM)
4. Submit MARKET orders for validated signals only
5. Log fills, mark signals as executed or cancelled
```

**Output:** Orders submitted at 9:30 AM, filled within first 30 seconds

**Gap protection (critical feature):**
```python
# Morning validation logic
signal = yesterday_signals['AAPL']  # Entry=150, stop=145
current_price = broker.get_quote('AAPL')  # Open=143

if current_price <= signal.stop:
    cancel(reason="Open below stop")
elif abs(current_price - signal.entry) / signal.entry > 0.03:
    cancel(reason="Gap >3%")
else:
    execute()
```

**Rationale:**
- Full control over execution (can validate, cancel, modify)
- Gap protection (reject if overnight move invalidates signal)
- Pre-market news reaction (can cancel if major news breaks)
- Defense in depth (signal was already validated last night, re-validate in morning)
- Matches backtest model (next-bar open execution)

**Alternative considered:**
- True MOO orders (submit to broker at 4:30 PM): Rejected — no gap protection, can't cancel easily, blind execution
- Single-step runner at open: Rejected — too rushed, no time to analyze signals generated that morning

**Execution timing:** Orders submitted at 9:30:00 AM, typically fill 9:30:05-9:30:30 (within first 30 seconds). For swing strategies holding days/weeks, 30-second delay is negligible vs gap protection benefit.

**Implementation files:**
- `scripts/paper_run_scanner.py` (new)
- `scripts/paper_run_executor.py` (new)
- `scripts/live_run_scanner.py` (new, same logic + safety checks)
- `scripts/live_run_executor.py` (new, same logic + confirmation)

**Trace:** Design doc `.worklogs/design/01-execution-timing-analysis.md`

---

## D-024: Execution Timing — 9:30 AM (Open), Track Data, Optimize Later
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** Signals generated at yesterday's close. When should orders execute? 9:30 AM (open), 10:00 AM (settled), noon, or later? Opening is chaotic, but waiting introduces signal drift.
**Decision:** Execute at **9:30 AM (market open)** for Stage 1. Track execution quality data. Optimize timing later if data shows a problem.

**Timing rationale:**

**Why 9:30 AM (within first 30 seconds):**
1. **Matches backtest model** — standard assumption is "next-bar open" execution
2. **Minimal drift** — 17.5 hours since signal vs 18+ hours if waiting
3. **Highest liquidity** — opening auction has most volume (easiest fills)
4. **Industry standard** — most systematic swing traders execute at open
5. **Slippage already modeled** — backtest accounts for opening volatility

**Why NOT 10:00 AM or later:**
1. **More drift** — conditions that triggered signal may have changed
2. **Backtest mismatch** — would need to re-backtest with delayed execution
3. **Miss entries** — price might run 2-3% by 10:00 AM (too late to enter)
4. **Tight stops** — if stop is 1-2%, price might hit stop before you even enter

**Opening volatility concern addressed:**
- Yes, 9:30-10:00 AM is highest volatility period
- But backtest slippage model (fixed $0.02/share) already accounts for this
- If live slippage is WORSE than backtest, will discover in Paper Trading phase
- Then can switch to 10:00 AM (but must re-backtest with that model)

**Track execution quality (before optimizing):**
```python
execution_log = {
    'expected_entry': 150.00,    # From signal
    'actual_fill': 150.75,       # Broker fill
    'slippage_pct': 0.5,
    'fill_time': '9:30:15',
    'symbol': 'AAPL',
    'liquidity': 'large-cap'
}
```

**After 50+ trades, analyze:**
- Avg slippage by time-of-day (9:30 vs 10:00 vs 11:00)
- Avg slippage by symbol type (large-cap vs mid-cap)
- Worst slippage events (what caused them?)

**Decision rule for changing timing:**
- IF data shows 9:30 AM slippage consistently >2× backtest slippage
- AND 10:00 AM slippage is consistently better
- THEN switch to 10:00 AM execution
- BUT must re-run ALL backtests with 10:00 AM model first

**Alternative timing models (deferred):**
- 10:00 AM "settled open": Valid if data proves opening hurts, but requires re-backtest
- Limit orders all day: Better fills but 20-30% non-fill rate (miss trades)
- VWAP/TWAP: Overkill for retail (100-500 share orders), only needed for 10k+ share orders

**Special case (future):** Symbol-specific timing
- Large-caps (>$10B): Execute at 9:30 AM (spreads tight)
- Small-caps (<$2B): Consider 10:00 AM or limit orders (opening imbalances worse)
- Implementation deferred until portfolio includes small-caps

**Rationale:**
- Don't prematurely optimize — start with industry standard (9:30 AM)
- Let data guide optimization, not theory
- Changing execution time requires re-backtesting (expensive)
- Keep simple for Stage 1, add complexity only if data demands it

**Trace:** Design doc `.worklogs/design/01-execution-timing-analysis.md`

---

## D-025: Corporate Actions Handling — Adjusted Prices for Lab, Active Checks for Live
**Date:** 2026-03-02
**Status:** CONFIRMED (Lab implementation done, Paper/Live deferred)
**Context:** Stock splits, mergers, spin-offs can invalidate live trading signals. For backtesting, adjusted prices handle splits retroactively. For live trading, splits happen in real-time and signals can execute at wrong prices (e.g., signal says "buy at $400" but stock split overnight to $200).
**Decision:** Different handling for backtesting (Lab) vs live trading (Paper/Live):

### Stage 1 (Lab Only) — Adjusted Prices (Passive)

**Approach:**
- yfinance provides **adjusted prices** — all historical splits already reflected retroactively
- Strategies use `adjusted_close` column (not `close`) for signals and indicators
- Quarterly data refresh captures new split adjustments (D-017)
- No active corporate action checks needed (not trading live)

**Why this works:**
- Splits already happened in the past → yfinance retroactively adjusted all prices
- Backtest sees smooth, continuous data (no "$400 → $200" jumps)
- Example: AAPL 4-for-1 split (Aug 2020) divides all pre-2020 prices by 4

**Current implementation:** ✅ Archived strategies already use `adjusted_close` column via pandas-ta

### Stage 2+ (Paper/Live) — Active Checks (Required)

**Problem:**
```
Day 1 (4:30 PM): Signal generated — Buy AAPL at $400
Day 2 (9:30 AM): AAPL split 2-for-1 overnight → opens at $200
                 Signal still says $400 → would buy $50 stock for $98!
```

**Four-layer protection:**

**Layer 1: Entry validation (catches large gaps)**
```python
# Morning executor (9:25 AM)
signal_entry = 400
current_price = 200  # Post-split

if abs(current_price - signal_entry) / signal_entry > 0.03:  # 50% deviation!
    cancel(reason="Price gap >3% (possible split)")
```

This catches splits AFTER they happen via price deviation.

**Layer 2: Corporate action checks (explicit detection)**
```python
# Morning executor (9:00 AM) — before Layer 1
actions = broker.get_corporate_actions(symbol='AAPL', date=today)

if actions:  # Split, merger, spin-off, etc.
    cancel_all_signals(symbol='AAPL', reason=f"Corporate action: {actions[0].type}")
```

Proactive check using broker's corporate action feed (Alpaca, Alpha Vantage, IEX Cloud).

**Layer 3: Post-fill validation (catch missed splits)**
```python
# After order fills
expected_risk = signal.entry - signal.stop  # $400 - $380 = $20
actual_risk = fill_price - signal.stop      # $200 - $380 = -$180 (INVALID!)

if actual_risk <= 0:
    alert("CRITICAL: Stop above entry - close position immediately")
```

If a split was missed, this detects invalid position sizing after the fact.

**Layer 4: Universe filtering (avoid split-prone stocks)**
```yaml
# config/compliance.yaml
exclude_conditions:
  recent_split_days: 90          # Don't trade stocks that split in last 90 days
  market_cap_min: 10_000_000_000 # Only large-caps (split less frequently)
```

Prevents signals from being generated for high-risk symbols.

### Implementation Plan

| Component | Priority | When | Status |
|-----------|----------|------|--------|
| Use adjusted_close | P0 | Lab | ✅ Done |
| Quarterly refresh | P0 | Lab | ✅ Logged (D-017) |
| Entry validation | P1 | Before Paper | ⏸️ Deferred (part of D-023) |
| Corporate action checker | P1 | Before Paper | ⏸️ Deferred (new module) |
| Post-fill validation | P2 | Before Paper | ⏸️ Deferred |
| Universe filter | P3 | Before Live | ⏸️ Deferred |

**New module (Paper/Live):**
```python
# src/serenity/system/corporate_actions.py (future)
class CorporateActionChecker:
    def check_pending_signals(self, signals) -> list[tuple[Signal, str]]:
        """Returns signals with corporate actions detected."""
        ...
```

**Rationale:**
- Lab (backtesting): Adjusted prices are sufficient — all splits already reflected retroactively
- Paper/Live: Splits happen in real-time — must actively check before executing signals
- Four-layer defense in depth (entry validation + explicit checks + post-fill + filtering)
- Quarterly refresh keeps backtests accurate as new splits occur

**Data sources for corporate actions (Paper/Live):**
- Alpaca: `/v2/corporate_actions` (free with account)
- Alpha Vantage: `CORPORATE_ACTIONS` endpoint (free tier)
- IEX Cloud: `/stock/{symbol}/corporate-actions` (paid)
- Polygon.io: `/v3/reference/splits` (paid)

**Alternative(s) considered:**
- Rely on broker auto-adjustment of orders: Rejected — not all brokers do this reliably, time window issues
- Only use entry validation (Layer 1): Rejected — catches splits after they happen, not proactive
- Manual monitoring: Rejected — not scalable, human error prone

**Trace:** Design doc `.worklogs/design/02-corporate-actions-handling.md`, `src/serenity/strategy/*/` (use of adjusted_close), D-017 (data refresh), D-023 (entry validation)

---

## D-026: Signal Allocation Strategy — No Backfill for Stage 1 (Option B)
**Date:** 2026-03-02
**Status:** CONFIRMED (upgrade to backfill deferred)
**Context:** Two-step execution model has two validation stages: Level 1 (portfolio constraints at night) and Level 2 (execution validation in morning). If Level 2 rejects signals, capacity opens up. Should we backfill from rejected signals, or accept under-allocation?
**Decision:** Use **Option B (no backfill)** for Stage 1. Accept occasional under-allocation. Upgrade to backfill (Option A) only if data shows chronic under-utilization (<70% avg) and capital grows (>$50k).

**Problem statement:**

```
Night (4:30 PM):
  - 10 signals generated
  - Level 1: Heat cap allows 5 → approve best 5
  - Save 5 as pending, discard other 5

Morning (9:25 AM):
  - Load 5 pending
  - Level 2: 2 rejected (gaps) → execute 3

Result: Under-allocated (capacity for 5, used 3)
Question: Backfill from the discarded 5?
```

**Three options evaluated:**

**Option A (Backfill):**
- Save approved (5) + waitlist (top 10 backups)
- Morning: If rejections occur, backfill from waitlist
- Re-run Level 1 + Level 2 on backfill candidates
- Complexity: High (waitlist storage, two-pass validation, heavy morning executor)
- Utilization: 90-95% (optimal)

**Option B (No Backfill):**
- Save approved (5) only, discard rejected
- Morning: Execute validated signals (3), accept under-allocation
- No backfill logic
- Complexity: Low (single-pass, lightweight morning executor)
- Utilization: 70-85% (good enough for Stage 1)

**Option C (Deferred Allocation):**
- Night: Save all candidates (10), no Level 1 selection yet
- Morning: Level 2 first → Level 1 on survivors → execute best 5
- Heavy morning executor (runs full Level 1 at 9:25 AM)
- Complexity: Medium
- Utilization: 90-95%

**Why Option B for Stage 1:**

**1. Tomorrow comes quickly** — Under-allocation on one day is not catastrophic:
```
Mon: Execute 3/5 (under-allocated)
Tue: Generate 12 new signals, execute 4/5
Wed: Execute 5/5 (full)

Weekly avg: 80% utilization (only 20% idle)
```

Single-day under-allocation is statistical noise over weeks/months.

**2. Capital efficiency over time, not per day** — For swing strategies with overlapping positions:
```
Typical week (5R heat cap):
Mon: Open 3 (3R deployed)
Tue: Open 2 (5R deployed — AT CAP)
Wed: No capacity (5R deployed)
Thu: 1 closes, open 1 (5R deployed — AT CAP)
Fri: 2 close, open 2 (5R deployed — AT CAP)

Avg heat: 4.4R / 5R = 88% deployed
```

By mid-week, typically at or near heat cap. Monday's under-allocation is irrelevant.

**3. Stage 1 constraints:**
- Capital: $5k-$15k (small)
- Max positions: ~5 concurrent (at 1% R)
- Universe: S&P 500 (500 stocks → plenty of signals)
- Strategy: Swing (5-15 day holds → high turnover)
- Signal frequency: 8-12/day (high)

**Result:** Backfill gains 1-2 extra trades/day (~5-10% better utilization) = ~$100/year on $10k account. Not worth the complexity.

**4. When backfill actually matters:**
- Low signal frequency (positional, 1-2/week) ❌ Not Stage 1
- Small universe (50 stocks, limited opportunities) ❌ Not Stage 1
- Large capital (>$100k, 5% = $5k/year impact) ❌ Not Stage 1
- Low rejection rate (<5%, backfill rarely helps) ⚠️ Unknown yet

**5. Complexity vs benefit:**
- Backfill adds: ~200-300 LOC (prioritizer, backfill logic, tests), heavy morning executor, cascading edge cases
- Backfill gains: 5-10% better utilization on $10k = $100/year
- **Not justified for Stage 1 (learning phase)**

**Implementation (Option B):**

**Night scanner (4:30 PM):**
```python
# Generate signals → filter → prioritize → risk eval
approved = risk_engine.evaluate_all(ranked_signals)

# Save approved only (no waitlist)
db.save_pending_signals(approved)
# Rejected signals discarded permanently
```

**Morning executor (9:25 AM):**
```python
# Load pending → corporate actions → Level 2 validation
validated = validate_all(pending_signals)

# Execute (no backfill)
execute_orders(validated)
# If under-allocated, accept it — tomorrow fills the gap
```

**Monitoring (trigger for upgrade):**
```python
# Track in daily portfolio snapshot
daily_utilization = actual_heat_r / max_heat_r

# After 90 days
avg_utilization = mean(daily_utilization)

if avg_utilization < 0.70:  # <70% for 3 months
    logger.warning("Chronic under-utilization - consider backfill (Option A)")
```

**Upgrade conditions (all must be met):**
1. Capital grows to >$50k (meaningful $$ impact)
2. Data shows chronic under-utilization (<70% avg for 3+ months)
3. Signal frequency stays high (8-12/day)
4. Rejection rate is significant (>20%)

**If all met → implement Option A** (backfill with waitlist). Otherwise stay with Option B.

**New component required (regardless of backfill choice):**

`SignalPrioritizer` — ranks signals when more generated than can be executed:
- Scores signals (strength + R:R ratio + confluence)
- Filters earnings announcements (within 3-day window)
- Dedups symbols (if multiple strategies signal same symbol, pick best)
- Filters existing positions (don't signal symbols already held)

```python
# src/serenity/portfolio/prioritizer.py (new module)
class SignalPrioritizer:
    def prioritize(self, signals, portfolio_state) -> list[Signal]:
        scored = self._score_signals(signals)
        filtered = self._filter_earnings(scored)
        deduped = self._dedup_symbols(filtered, portfolio_state)
        return sorted(deduped, key=score, reverse=True)
```

This component runs at Level 1 (night) to select which 5 of 10 signals to approve.

**Rationale:**
- Stage 1 = simplicity > optimization (learning phase, small capital)
- Daily under-allocation smooths out over weeks (not catastrophic)
- Tomorrow's scan fills empty slots (high signal frequency)
- Backfill is premature optimization for $10k account ($100/year gain vs 2 weeks dev time)
- Data-driven upgrade path: track utilization, upgrade only if chronic problem

**Alternative(s) considered:**
- Option A (backfill): Rejected for Stage 1 — too complex, marginal benefit
- Option C (deferred allocation): Rejected — heavy morning executor, time pressure at 9:25 AM

**Trace:** Design doc `.worklogs/design/03-signal-allocation-backfill.md`, D-023 (two-step execution), D-022 (universal rules layering)

---

## D-027: Strategy Directory Structure — Subdirectories for Cohesion
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** Strategies are first-class entities (concept + code + config + tests). Current structure scatters components across 3 directories (src/, config/, tests/). Should we organize as self-contained modules with all components in one place?
**Decision:** Use **hybrid approach** — strategy subdirectories under `src/serenity/strategies/` with README + code + configs co-located. Tests stay in `tests/` (Python convention).

**Current structure (scattered):**
```
src/serenity/strategy/
  ├── pullback.py
  └── breakout.py
config/strategies/
  ├── pullback.yaml
  └── pullback_aggressive.yaml
tests/strategy/
  └── test_pullback.py
```

**New structure (cohesive):**
```
src/serenity/strategies/
  ├── base.py
  ├── registry.py
  ├── pullback/
  │   ├── __init__.py
  │   ├── README.md               # Draft (hypothesis in plain English)
  │   ├── strategy.py             # Implementation
  │   ├── config.yaml             # Base config
  │   ├── config_aggressive.yaml  # Variation 1
  │   └── config_conservative.yaml # Variation 2
  └── breakout/
      ├── README.md
      ├── strategy.py
      └── config.yaml

tests/strategies/
  ├── pullback/
  │   └── test_strategy.py
  └── breakout/
      └── test_strategy.py
```

**Key benefits:**

**1. Cohesion** — All strategy components in one directory:
```bash
$ ls src/serenity/strategies/pullback/
README.md               # What is this strategy? (plain English draft)
strategy.py             # How is it implemented?
config.yaml             # What are the parameters?
config_aggressive.yaml  # What variations exist?
```

One directory, complete picture. No jumping between `src/`, `config/`, `tests/`.

**2. README as Draft (Tier 0)** — Before any code, articulate hypothesis in plain English:
```markdown
# pullback/README.md

## Hypothesis
Buy pullbacks to 20 MA in uptrends when RSI shows strength.

## Entry: Price > 50 MA, touched 20 MA, RSI 40-60
## Stop: 1.5 ATR below entry
## Target: 2.5R

## Variations
- Aggressive: RSI 30-70, target 3.0R
- Conservative: RSI 45-55, target 2.0R
```

This IS the draft. Forces clear thinking before coding. Ties to D-015 (Three Tiers).

**3. Config co-location** — Multiple YAML variants live next to the code they configure:
```
pullback/
  ├── config.yaml              # Base (balanced)
  ├── config_aggressive.yaml   # Higher R, wider RSI
  └── config_conservative.yaml # Lower R, tighter RSI
```

Immediately clear these are versions of the same strategy.

**4. Git history is meaningful** — Full strategy evolution in one log:
```bash
$ git log src/serenity/strategies/pullback/
# Shows: draft changes, code evolution, config tweaks, all cohesive
```

vs scattered (3 separate files, hard to see full story).

**5. Shareability** — Distribute strategies as self-contained modules:
```bash
$ tar -czf pullback_strategy.tar.gz src/serenity/strategies/pullback/
# Recipient gets: concept, code, configs, all self-contained
```

**6. Mental model alignment**
- How you think: "Working on pullback strategy"
- What you do: `cd src/serenity/strategies/pullback/`

**Import paths (clean):**
```python
# Before:
from serenity.strategy.pullback import Pullback

# After:
from serenity.strategies.pullback import Pullback

# Implementation in __init__.py:
from .strategy import Pullback
```

**Config loading (updated):**
```python
# Old: config_dir / "strategies" / "*.yaml"
# New: strategies_src_dir / "*" / "config*.yaml"

for strategy_dir in strategies_src_dir.iterdir():
    if strategy_dir.is_dir() and strategy_dir.name not in ['__pycache__', 'archive']:
        for config_file in strategy_dir.glob("config*.yaml"):
            config = load_yaml(config_file)
            strategies[config['name']] = config
```

Configs now loaded from strategy subdirectories (not separate `config/` dir).

**README.md template (living document):**
```markdown
# Strategy: [Name]
**Status:** Draft | Development | Lab | Paper | Live

## Hypothesis
[What edge? Why does it work?]

## Entry Conditions
1. [Condition 1]
2. [Condition 2]

## Exit Rules
**Stop:** [Method]
**Target:** [Method]

## Parameters
| Param | Base | Aggressive | Conservative |
|-------|------|------------|--------------|
| ...   | ...  | ...        | ...          |

## Iteration Log
### 2026-03-05: Initial draft
[Notes]
### 2026-03-10: Backtest results
[Findings]
```

This becomes the **living document** — updated as strategy evolves through Draft → Lab → Paper → Live.

**Migration:**
1. Create `src/serenity/strategies/` (plural)
2. Move `base.py`, `registry.py` from old `strategy/`
3. For each new strategy: create subdirectory with README + strategy.py + config*.yaml
4. Update config loader to scan subdirectories
5. Update imports: `serenity.strategy` → `serenity.strategies`
6. Tests mirror structure in `tests/strategies/`

**Trade-offs accepted:**
- Config loader slightly more complex (scan subdirs, not just top-level *.yaml)
- Small refactor (move files, update imports)
- Tests stay in separate `tests/` (Python convention) — could co-locate if desired

**Alternative considered:**
- Root-level `strategies/` (not under `src/`): Rejected — breaks Python package structure, awkward import paths
- Keep scattered structure: Rejected — cohesion > convention for self-contained strategy modules
- Co-locate tests in strategy subdirs: Deferred — unconventional but possible (configure pytest)

**Rationale:**
- Strategies are first-class entities (not just "code files") — deserve self-contained organization
- README as draft forces clear hypothesis before coding (prevents premature implementation)
- Config co-location makes variations explicit (easy to see/compare parameter differences)
- Git history becomes meaningful (full strategy story in one log)
- Solo developer + personal trading system = cohesion > convention
- Python package structure preserved (valid imports, IDE support)

**Implementation priority:** Apply to next new strategy onboarding. Archive old strategies remain as-is (already in `archive/`).

**Trace:** Design doc `.worklogs/design/04-strategy-directory-structure.md`, D-015 (Three tiers — README = Tier 0)

---

---

## D-028: Two-tier module organization (strategies vs infrastructure)
**Date:** 2026-03-02
**Status:** CONFIRMED
**Context:** After deciding on self-contained strategy subdirectories (D-027), question arose: should we extend this pattern to all modules (risk, backtest, data, etc.) for "mental mapping"?

**Decision:** Two-tier approach — strategies get self-contained subdirectories, infrastructure modules get README.md only

**Tier 1 (Strategies):**
```
src/serenity/strategies/
  ├── pullback/
  │   ├── README.md (draft)
  │   ├── strategy.py
  │   └── config*.yaml
  └── breakout/
```

**Tier 2 (Infrastructure):**
```
src/serenity/risk/
  ├── README.md         # Module overview only
  ├── engine.py
  └── ...

config/risk.yaml        # Global configs stay here
tests/risk/             # Tests stay here
```

**Rationale:**

**Strategies ≠ Infrastructure:**

1. **Strategies multiply** (5-10+ in production) → organization matters
   - Infrastructure is singleton (1 risk engine, 1 backtest) → less critical

2. **Strategies are independent** (own lifecycle, can deploy separately)
   - Infrastructure is tightly coupled (backtest calls risk, risk calls data)

3. **Strategy configs are instance-specific** (pullback.yaml, breakout.yaml)
   - Infrastructure configs are global (risk.yaml applies to all strategies)

4. **Mental mapping strong for strategies** ("working on pullback" → `cd pullback/`)
   - Mental mapping weak for infrastructure ("fixing risk" → `cd risk/` — already matches)

**README.md for infrastructure provides mental mapping benefit without breaking Python conventions:**
- Documentation co-located with code
- No custom pytest config needed
- No import path changes
- Zero complexity overhead

**Alternative(s) considered:**
- **Extend subdirectory pattern to all modules:** Rejected — breaks Python conventions (tests in src/, global configs co-located with modules) for minimal gain. Config semantics wrong (global config shouldn't live in module subdirectory).
- **Keep infrastructure as-is (no READMEs):** Considered — but READMEs provide documentation benefit at zero cost
- **Microservices now:** Rejected — too early. Stage 1-2 = monolith. Stage 3 (cloud, $100k+) may extract services, but that's deployment architecture (not codebase organization)

**Implementation:**
1. Add README.md to each infrastructure module (core, data, risk, backtest, analytics, journal, universe)
2. Apply strategy subdirectories to new strategies only (per D-027)
3. Keep global configs in `config/`
4. Keep tests in `tests/` (mirror src/ structure)

**Key insight:** Not all modules are created equal. Strategies are first-class entities with independent lifecycles. Infrastructure modules are interconnected system components. Organize accordingly.

**Trace:** Design doc `.worklogs/design/05-module-organization-strategies-vs-infrastructure.md`, D-027 (Strategy directory structure)

---

## D-029: Kill Switch Parameters — Wider Window, Lower Threshold for 28% WR Strategy
**Date:** 2026-03-03
**Status:** CONFIRMED
**Context:** First full-universe backtest (466 symbols, 2022–2024) produced 80 trades on
the baseline run. Adding trailing stops caused trades to drop to 32 — a ~60% reduction
traced to the kill switch halting trading mid-backtest. Root cause: the `low_profit_factor`
switch (rolling 20 trades, threshold 1.1) fires constantly on a strategy with true PF ≈ 1.0,
because 20-trade PF variance is enormous at a 28% win rate.

**Decision:** Tune kill switch params:
- `negative_expectancy`: rolling_trades 30→40, threshold_r 0.0→-0.15
- `low_profit_factor`: rolling_trades 20→40, threshold 1.1→0.75

**Rationale:**
- True PF of pullback_minimal ≈ 1.006 (0.287×2.5R / 0.713×1R). A 1.1 threshold is above
  the strategy's expected PF — it was guaranteed to fire from normal variance, not failure.
- 20-trade window: at 28.7% WR, SD of win rate ≈ 10.1% → PF can easily drop to 0.5 by
  chance even when the strategy is working. 40 trades reduces this variance significantly.
- threshold 0.75 is meaningfully below true PF (0.75 < 1.006) — only fires when something
  is clearly wrong (e.g., WR drops to ~18% sustained over 40 trades).
- threshold_r -0.15 allows cold streaks; only fires if mean R is persistently terrible.
- max_drawdown switch unchanged (multiplier 1.5 → fires at 15% DD, still appropriate).

**Alternative(s) considered:**
- Disable low_profit_factor entirely — rejected, still want a PF-based circuit breaker
- Further widen to 60 trades — possible but want to keep some sensitivity
- Raise activate_after_r for trailing (reduces day trades but doesn't fix kill switch)

**Trace:** `config/risk.yaml` → `kill_switches`, `src/serenity/domain/risk/kill_switch.py`

---

## Template for New Decisions

```markdown
## D-030: Three-State Market Regime Filter — SPY 200MA Slope
**Date:** 2026-03-03
**Status:** FLAGGED — detection logic is correct; application as binary gate is superseded by D-033
**Context:** Pullback strategy suffers badly in bear markets (2022 driving 23%+ max DD).
  Entering pullbacks in a falling market chases falling knives.
**Decision:** Implement a global regime gate using SPY 200MA slope. Three states:
  BULL (slope > +0.5% over 20 days AND SPY > MA) — trade;
  NEUTRAL (|slope| <= 0.5%) — skip;
  BEAR (slope < -0.5% OR SPY < MA) — skip.
  Gate evaluates once per day, blocks all signals for the day if not BULL.
**Rationale:**
- SPY 200MA slope is a well-established macro filter (used in many systematic trend systems)
- Three states preferred over binary ON/OFF — avoids whipping in/out during sideways markets
- SPY data is never in the trading universe (guard enforced)
- Graceful fallback if SPY data is not ingested (filter simply inactive)
- All parameters configurable in YAML (use_regime_filter, regime_ma_period, regime_slope_period,
  regime_slope_threshold)

**Alternative(s) considered:**
- Binary SPY > 200MA only: simpler but whippy near the MA (NEUTRAL state handles this)
- Per-symbol regime filter: more granular but defeats the purpose of a global macro gate
- VIX threshold: already have VIX-based position sizing; regime is a different layer

**Trace:**
- `src/serenity/domain/market/regime.py` — MarketRegime enum + detect_regime()
- `src/serenity/domain/market/__init__.py` — package exports
- `src/serenity/domain/strategies/pullback/strategy.py` — regime gate in compute_signals()
- `config/strategies/pullback/pullback_minimal.yaml` — use_regime_filter + params

---

## D-031: Kill Switch Release — Regime-Based for Expectancy/PF, Equity Recovery for Drawdown
**Date:** 2026-03-03
**Status:** SUPERSEDED — replaced by D-039 (four-state risk ladder)
**Context:** Kill switch has no release mechanism. 2021–2024 backtest shows 2.5 years of
  zero activity after kill switch fired in late 2021 crash. Rolling trade window permanently
  polluted by bad trades from the triggering period.
**Decision:** Regime recovery for all three triggers. Release when regime turns BULL
  (SPY 200MA + positive slope) AND stays BULL for N consecutive trading days (default: 10).
**Rationale:**
- Equity recovery was initially proposed for max drawdown trigger, but is equally circular:
  when trading halts, all positions eventually close, equity becomes cash and sits flat —
  drawdown percentage is frozen and can never recover without trading.
- Regime is the causal root cause of all three triggers in a systematic equity strategy.
  When conditions resolve, the strategy earns another chance regardless of which trigger fired.
- N-day confirmation window (10 days) prevents re-engaging on a brief regime tick-over.
- Reuses detect_regime() already called daily — no new infrastructure.
- Future extension: paper trading mode replaces/augments regime-based release when live
  execution layer is built (strategy proves recovery on paper before re-engaging live).

**Alternative(s) considered:**
- Time-based cooldown (N trading days): arbitrary, not evidence-based
- Equity recovery for drawdown trigger: circular — equity sits flat when not trading
- Manual reset only: too restrictive for backtesting; appropriate for live only

**Trace:**
- `design/09-kill-switch-release.md` — full design with state machine and config schema
- `src/serenity/domain/risk/kill_switch.py` — implementation target
- `src/serenity/domain/risk/engine.py` — passes regime to kill switch check

---

## D-032: Multi-Strategy Portfolio is the Right Unit of Analysis
**Date:** 2026-03-03
**Status:** CONFIRMED
**Context:** Single-strategy backtests show long idle periods (pullback sits out during
  bear/neutral regimes). Comparing individual strategy returns to SPY buy-and-hold is
  misleading — each strategy is designed to work only in its regime.
**Decision:** The portfolio of 3–5 strategies is the correct unit for performance
  measurement. Each strategy fills a regime niche; capital migrates to the active strategy.
  Individual strategy assessment asks: "does it contribute positively to portfolio Sharpe?"
  not "does it beat SPY?"
**Rationale:**
- Regime-strategy matrix: pullback (bull), mean reversion (bear/neutral), breakout (bull),
  volatility (chop) — different strategies active in different conditions
- Portfolio max drawdown should be lower than any individual strategy (regime diversification)
- Kill switch "sitting out" is correct per-strategy behavior — capital redeployed to other
  strategies at portfolio level, not left idle
- Next experiment: run pullback + mean_reversion simultaneously to validate equity curve
  smoothing empirically

**Trace:**
- `design/10-multi-strategy-portfolio.md` — full design with roadmap and metrics framework

---

## D-033: Regime is a Risk Modifier, Not a Strategy Gate
**Date:** 2026-03-03
**Status:** CONFIRMED — supersedes D-030 application layer
**Context:** Binary regime gate (BULL=trade, NEUTRAL/BEAR=skip) baked into strategy
  layer is the wrong architecture. Discovered via deep-dive doc 08-strategies-vs-regimes.md.
**Decision:** Regime detection (`detect_regime()`) remains valid. How it is applied
  changes entirely: regime adjusts R scale and heat cap in the risk engine; strategies
  generate signals in all regimes. No strategy is ever fully switched off by regime.
**Rationale:**
- Strategies should experience regimes, not be gated by them (deep-dive doc principle)
- Misclassification risk: binary gates fire too early/late as markets transition gradually
- Wrong layer: strategy's job is finding setups; risk engine's job is sizing
- "Survive cheaply" in bad regimes is better than "go blind" — strategy stays calibrated
- Enables clean overlay architecture: regime overlays patch risk params, not entry logic

**Practical mapping:**
- BULL: r_scale=1.0, heat_cap_scale=1.0 (full deployment)
- NEUTRAL: r_scale=0.5, heat_cap_scale=0.5 (reduced exposure)
- BEAR: r_scale=0.25, heat_cap_scale=0.25 (minimal exposure, survive cheaply)

**Supersedes:** D-030 (application as binary gate)
**Flags:** D-031 (regime-based kill switch release is regime-switching by another name)
**Trace:** `design/12-regime-as-risk-modifier.md`

---

## D-034: Config and Experiment Architecture — Lab Pipeline
**Date:** 2026-03-03
**Status:** CONFIRMED — design complete, implementation pending
**Context:** Named configs can't cover the combinatorial space of strategy variants ×
  stop methods × exit rules × regime settings × parameter values. Naming standard
  was constraining what we could test — "fish line vs net" problem.
**Decision:** Three-layer architecture:
  1. Named configs (v1, v2) — promoted winners only, identity defined by core signal logic
  2. Overlays — strategy-agnostic patches for stops/exits/regime, live in `config/overlays/`
  3. Grid configs — lab only, two types: `pullback_flatgrid` (coarse cross-product) →
     `pullback_focusgrid` (targeted drill-in). Results tracked by experiment ID, not name.
**Rationale:**
- Lab needs a net, not a fish line — no naming constraints on exploration
- Names imply stability and promotion; unnamed grid runs are disposable
- Overlays are cross-cutting (same ATR stop applies to any strategy) → shared location
- Coarse-to-fine pipeline: flatgrid identifies promising regions, focusgrid drills in,
  winner gets promoted to a named config
**Trace:** `design/13-config-and-experiment-architecture.md`

---

## D-035: Overlays are Strategy-Agnostic and Live in config/overlays/
**Date:** 2026-03-03
**Status:** CONFIRMED — design complete, implementation pending
**Context:** Stop method, trailing exit, and regime adjustment are orthogonal to core
  signal logic and apply to any strategy. Housing them inside strategy directories
  creates duplication and coupling.
**Decision:** Overlays live in `config/overlays/{stops,exits,regime}/`. They are
  partial config patches deep-merged onto a base config at load time. The same
  `atr_stop.yaml` overlay works for pullback, mean reversion, and breakout.
**Constraint:** Requires standardized config key paths for overlay-able dimensions
  (`stop_rules.*`, `exit_rules.*`, `risk_adjustments.*`) across all strategy configs.
**Trace:** `design/13-config-and-experiment-architecture.md`

---

## D-036: Portfolio-Level Kill Switch — Global Phase 1 Gate
**Date:** 2026-03-03
**Status:** SUPERSEDED — folded into D-039 (risk ladder Kill Switch state at ≥ 20% DD)

---

## D-037: Wash Sale — Track Now, Don't Block
**Date:** 2026-03-03
**Status:** CONFIRMED — implementation pending
**Context:** Wash sale rule prevents claiming a tax loss if the same security is
  repurchased within 30 days of selling at a loss. Deep-dive doc 09 clarifies:
  wash sale is a tax accounting rule, not a trading rule — don't let it gate entries.
**Decision:** Track wash sale events for accounting accuracy but do not block trades.
  Log a warning when a wash sale would occur. Configurable via `track_wash_sales: true`
  in backtest config (default: true). No blocking behaviour.
**Rationale:**
- "Strategy first, accounting second" — thesis principle from deep-dive 09
- Blocking would distort backtests vs real trading where the rule applies post-facto
- Tracking keeps performance reporting honest (deferred losses, adjusted cost basis)
- Configurable flag allows disabling in early lab runs where tax tracking is noise
**Not implemented:** wash sale is not yet in the codebase. Build as track-only from the start.
**Trace:** `design/11-signal-pipeline-architecture.md` — Phase 3 signal validation (warning, not gate)
**Source:** `docs/ai-chats/deep-dives/09-was-sales.md`

---

## D-038: Ethical Deny List — Symbols Grouped by Category
**Date:** 2026-03-03
**Status:** CONFIRMED — implementation pending
**Context:** Universe deny list is currently symbol-specific and flat. Ethical
  filtering needs semantic organization.
**Decision:** Symbols only (not sector-level), but structured as named groups:
  tobacco, weapons, private_prisons, etc. Each group contains explicit ticker list.
**Example config:**
```yaml
ethical_denylist:
  tobacco: [MO, PM, BTI]
  weapons: [LMT, RTX, NOC]
  private_prisons: [GEO, CXW]
```
**Rationale:**
- Symbol-level precision: only blocks what we consciously choose to exclude
- Grouped structure makes it readable, auditable, and easy to extend
- Semantic grouping allows future sector-level blocking without breaking structure
- Flat symbol list would lose the reasoning behind why each symbol is excluded
**Trace:** `design/11-signal-pipeline-architecture.md` — Phase 0 universe construction

---

## D-039: Four-State Risk Ladder — Graduated Risk Reduction
**Date:** 2026-03-03
**Status:** CONFIRMED — implementation pending
**Context:** Binary kill switch (on/off) is too coarse. Systems fail because they
  only have two states: Normal → Panic. A graduated ladder prevents this.
  Deep-dive docs 10 and 11 establish the risk ladder as the right architecture,
  anchored to 20% max drawdown tolerance.
**Decision:** Replace binary kill switch with a four-state risk ladder:
  Normal (1R, 5R heat) → Caution (0.75R, 4R heat) → Defensive (0.5R, 3R heat)
  → Kill Switch (no new entries). Triggered by portfolio DD thresholds (8%/14%/20%)
  OR per-strategy consecutive loss streaks (6/8/10). Only R and heat cap change —
  never strategy logic.
**Recovery:** Kill Switch → 10-day pause → restart at Defensive → climb gradually.
  Caution→Normal requires DD < 5%. No instant jumps.
**Additional rule:** No Lab→production promotions when in Defensive or Kill Switch.
**Rationale:**
- Gradually de-risks before reaching the kill switch — makes kill switch rare
- Per-strategy loss streaks + portfolio DD are orthogonal and independent triggers
- Time-based release (10 days) is simple, mechanical, not regime-dependent
- Regime modifier (design/12) and risk ladder compose independently
- "Climbing up slower than climbing down" prevents overconfidence after recovery
**Supersedes:** D-031 (regime-based release), D-036 (portfolio kill switch)
**Trace:** `design/14-risk-ladder.md`
**Source:** `docs/ai-chats/deep-dives/10-kill-switch.md`, `docs/ai-chats/deep-dives/11-risk-ladder.md`

---

## D-040: Pipeline Vocabulary — Zone + Stage + Model
**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** Multiple naming conflicts arose: "stage" overlapped with system evolution stages (Stage 1/2/3),
  "v1/v2/v3" version suffixes overlapped with generic software versioning. Needed non-conflicting vocabulary
  for (a) pipeline checkpoints and (b) promoted/optimized strategy configs.
**Decision:**
- **Zone**: Lab / Paper / Live — the three environments a strategy progresses through
- **Stage**: The step within each zone (e.g., "Lab Zone - Stage 2" = walk-forward). "Stage" kept deliberately;
  disambiguated by the Zone prefix. Revisit if naming proves confusing.
- **Model**: A promoted, tested strategy configuration (e.g., `m001`, `m002`). Opaque sequential ID with a
  registry file mapping IDs to human descriptions. Replaces ad-hoc v1/v2/v3 suffixes for promoted configs.
**Rationale:**
- Zone prefix makes "stage" unambiguous in context ("Lab Zone Stage 2" ≠ "Stage 1 business phase")
- Opaque model IDs (m001, m002) avoid implying linear improvement — each model may explore a different
  hypothesis. Registry provides human-readable descriptions without polluting the ID space.
- "Model" fits the mental model of systematic trading (ML parallels, drug-trial parallels) without
  being overly technical.
**Alternatives considered:**
- "Gate": rejected — conflicts with order flow / funnel terminology
- "Lap": liked briefly for cyclic feel ("Lab Zone Lap 2"), but "stage" with Zone prefix achieves same clarity
- "Step": clean but generic; Zone + Stage provides more semantic weight
- Semantic versioning (pullback_2.3.11): appealing for granularity but doesn't map naturally to our pipeline
**Trace:** Naming used in checkpoints, plans, and future config registry. Model IDs start at m001.

---

## D-041: Parameter Optimization — Flatgrid + Bayesian in Parallel
**Date:** 2026-03-04
**Status:** CONFIRMED (design decision; implementation deferred)
**Context:** After completing the flatgrid → focusgrid pipeline for pullback_v3, discussed
  whether Bayesian optimization (Optuna) should replace or complement grid sweeps.
**Decision:** Run flatgrid and Bayesian **in parallel**, then cross-interpret results.
  They are complementary, not alternatives — each answers a different question.
- **Flatgrid**: maps the full landscape, reveals structural patterns (e.g. "ADX always hurts"),
  gives intuition about the parameter space. Always runs first for a new strategy.
- **Bayesian (Optuna)**: finds the precise optimum efficiently, searches continuous parameter
  ranges, scales to large spaces. Replaces the manual focusgrid for fine-tuning.
- **Cross-interpretation rule**: if both agree on the winner → high confidence in promotion.
  If they disagree → investigate before promoting.
**Rationale:**
- Focusgrid was a manual substitute for Bayesian — we read flatgrid results and hand-crafted
  targeted combos. Bayesian automates that step and does it more precisely.
- Flatgrid insight (full landscape) cannot be replaced by Bayesian — it only finds the optimum,
  not the shape of the space around it.
- Running both in parallel is feasible at our current scale (~2.5hrs for 144 combos).
**Alternatives considered:**
- Flatgrid → Bayesian (sequential): redundant — Bayesian already does the focusgrid job
- Bayesian only: loses landscape insight, can't spot structural patterns across the whole space
**Trace:** `design/15-ml-optimization-and-analysis.md` (Level 1 section)
**Implementation:** `cli/bayes_runner.py` (to be built; Optuna as the optimizer)

---

## D-042: ML Scope for Serenity Stages
**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** After exploring ML possibilities for parameter optimization and signal analysis,
  needed to define what belongs in Stage 1 vs later stages without going down rabbit holes.
**Decision:**
- **Stage 1**: Two focused ML additions, both read-only/additive:
  1. `cli/bayes_runner.py` — Bayesian optimization (Optuna) as parallel track alongside flatgrid.
     Build when onboarding the next strategy (natural trigger). P2.
  2. `cli/analyze_features.py` — Feature importance script (Random Forest) on trades CSV.
     Post-hoc analysis only, no engine changes. P2.
- **Stage 3-4**: Full ML enablement — RF surrogate models, multi-window optimization,
  ML signal generation. Requires 2+ years of live trade data.
- **Core pipeline unchanged**: grid sweep → focusgrid → promotion stays as-is. ML is an
  add-on layer, never a replacement for the systematic foundation.
**Rationale:**
- ML signal generation needs large, stable sample sizes — 55 trades/year is too few
- Non-stationarity of financial time series makes early ML fragile and hard to debug
- Bayesian and feature importance are self-contained scripts, bounded scope, high value
- "Keep it serene" — complexity should be proportional to the stage of the system
**Trace:** `design/15-ml-optimization-and-analysis.md`
**Supersedes:** none. Complements D-041 (Bayesian optimization decision).

---

## D-043: Config Hierarchy Naming — Strategy / Model / Setup

**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** Needed precise vocabulary to distinguish (a) the algorithm, (b) a tuned parameter set, and
  (c) a runtime combination with overlays — particularly to know what is being validated during backtesting.
**Decision:**
- **Strategy**: The algorithm (Python class, e.g. `PullbackStrategy`). Defines signal logic, not parameter values.
- **Model**: Strategy + specific tuned parameter set, committed as a YAML file (e.g. `pullback_m001`). The stable,
  named, versioned unit. Backtest results are attributed to a model. Registry in `config/strategies/<strategy>/model-registry.yaml` (see D-045).
- **Setup**: A model + one or more overlays applied at runtime (e.g. `pullback_m003 --overlay stops/atr_stop`).
  Ad-hoc, not committed. Used for experimentation. If a setup proves better, it is promoted to a new model.

**Backtesting implication:**
- Running without overlays → testing a **model** → results go in the model registry as validation data.
- Running with overlays → testing a **setup** → results are scratch/exploration, not attributed to the model.
- Grid runner and walk-forward only operate on models (no overlay support). `backtest.py` can do either.

**Rationale:**
- "Config" was too generic and overloaded (YAML files, system config, runtime config all called "config")
- "Setup" is natural trading vocabulary ("my current pullback setup") and clearly implies model + customization
- The three-layer hierarchy maps cleanly to: code → data → runtime

**Trace:** D-040 established "model" vocabulary; this decision extends it with "strategy" and "setup" layers.

---

## D-044: Run Manifests — Pipeline-Wide Reproducibility
**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** Backtest, grid sweep, and walk-forward runs each produce output artifacts (CSVs, PDFs,
  charts) but nothing captured the complete specification that produced them: which model, which
  risk config, which overlays, which date range, which universe. Without this, reproducing any
  run or comparing two runs requires manual reconstruction from CLI history.
**Decision:** Every CLI run (backtest, grid_sweep, walk_forward) writes a `manifest.yaml` to
  its results directory. The manifest captures: run_id, run_type, timestamp, status, full model
  config snapshot (model_dump), full risk config snapshot (model_dump), overlays applied, run
  params (dates, universe, symbols_count), and results (metrics written at run completion).
  Status transitions: in_progress → completed | failed.
**Rationale:**
- One file per run provides instant context: open the results dir, read manifest.yaml, know exactly
  what produced these results — no CLI history mining required.
- Full config snapshot (not just the name) guards against config drift: even if pullback_m003.yaml
  is later edited, the manifest records what the config said at run time.
- Overlays captured separately from model config (D-043 vocabulary: setup = model + overlays).
- write_manifest / update_manifest API is intentionally minimal and write-only — no reader API
  needed at this stage.
- PyYAML already in project (no new dependencies).
**Alternatives considered:**
- JSON instead of YAML: rejected — YAML is more human-readable for config inspection.
- Append to a run registry file: rejected — one-file-per-run is simpler and self-contained.
- Auto-read manifests to build a run database: deferred — useful later, not needed now.
**Trace:**
- `src/serenity/analytics/manifest.py` — write_manifest, update_manifest
- `src/serenity/analytics/__init__.py` — exports
- `cli/backtest.py`, `cli/grid_runner.py`, `cli/walk_forward.py` — integration points

---

## D-045: Per-Strategy Model Registry
**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** The model registry for pullback lived at `config/registry/pullback_models.yaml` — a central
  directory that would grow into a flat list of files as more strategies are added. Nothing else lived in
  `config/registry/`; it was a directory-of-one with no clear path to scaling.
**Decision:** Model registry lives at `config/strategies/<strategy>/model-registry.yaml` instead of a
  central `config/registry/` directory. First instance: `config/strategies/pullback/model-registry.yaml`.
  The old `config/registry/` directory has been removed.
**Rationale:**
- Cohesion: registry lives next to the model YAML files it references (same `config/strategies/pullback/` dir)
- Isolation: strategies evolve independently — pullback registry changes don't touch breakout's directory
- Discoverability: all strategy artifacts (models, registry, grid configs) live in one place per strategy
- Scales naturally: adding a new strategy means creating `config/strategies/<name>/` with its own registry
- Aggregation: a future query tool can glob `config/strategies/*/model-registry.yaml` when cross-strategy views are needed
**Alternatives considered:**
- Keep central `config/registry/`: rejected — poor cohesion, scales into an unstructured flat list
- One combined multi-strategy registry file: rejected — tight coupling between independent strategies
**Trace:** `config/strategies/pullback/model-registry.yaml` (new location)

---

## D-046: Manifest creation — CLI-internal (deferred refactor)
**Date:** 2026-03-04
**Status:** DEFERRED
**Context:** Each CLI script (`backtest.py`, `grid_runner.py`, `walk_forward.py`) creates the run manifest
  inline after resolving args and configs. The manifest is a side-effect of the CLI run, not a first-class
  input. The alternative — constructing a `RunSpec`/manifest object externally and passing it to the engine —
  was evaluated.
**Decision:** Keep the current CLI-internal manifest creation approach. Do not introduce a RunSpec parameter
  layer yet. This is the correct design for a single-entrypoint CLI workflow.
**Rationale:**
- No programmatic batch runner exists today; the RunSpec pattern has no payoff yet
- Adding a RunSpec construction layer now introduces complexity without immediate benefit
- The refactor will be naturally motivated when a rolling-window orchestrator or batch runner is built
- The design of RunSpec should emerge from the orchestrator's actual needs, not be designed speculatively
**Alternative considered:** Caller constructs a RunSpec/manifest object first, then passes it to the engine
  function. CLI becomes a thin wrapper that builds RunSpec from args and delegates. This is the right
  design for batch/programmatic use — just not yet.
**Trigger for revisit:** When implementing a rolling-window backtesting orchestrator or any component that
  launches more than one run programmatically.
**Design doc:** `design/16-manifest-as-run-spec.md`

---

## D-047: Regime-Aware Parameter Sensitivity — RF Spike
**Date:** 2026-03-04
**Status:** CONFIRMED (spike only — not production)
**Context:** Grid sweeps optimise parameters against a single time window. A parameter
  combination that scores well on a full-period sweep may be regime-tuned rather than
  structurally robust. No systematic method exists today to distinguish robust parameters
  from regime-specific ones.
**Decision:** Run regime-sliced grid sweeps (bear, recovery, bull, full-period windows),
  build a results matrix (combo × regime → expectancy), and use a scikit-learn
  RandomForestRegressor to rank parameter importances. Implement as an isolated Jupyter
  notebook spike. scikit-learn is a spike-only dependency — not added to the main pipeline.
**Rationale:**
- RF captures parameter interactions that simple groupby aggregations miss
- Regime-sliced results matrix gives signal on which params are robust vs. regime-tuned
- Spike container keeps ML out of the production pipeline
- Output is qualitative design input for m004, not a mechanical selection rule
**Boundary:** Informs model design only. Walk-forward OOS validation remains the gate
  for promoting any new model. This does not replace or shortcut that process.
**Trigger for execution:** After rolling window WF results reviewed + regime-sliced
  grid sweeps complete.
**Design doc:** `design/18-regime-aware-param-sensitivity.md`

---

## D-048: Tiered model registry with hypothesis tracking
**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** Model registry was a flat list of promoted models with inline `status` fields
  (active/reference). Hypothesis testing (m003_hXX variants) needed a home that preserves
  audit trail without polluting the promoted model list. A flat structure gives no clear
  place to record experiments-in-progress or failed experiments.
**Decision:** Four tiers in `model-registry.yaml` — active (current production candidate),
  reference (validated historical baselines, not traded), hypothesis (controlled experiments,
  one change per entry, manually maintained, never written by CLI), retired (failed hypothesis
  runs, kept for institutional memory). Paper and live tiers added when those stages begin.
  Hypothesis entries carry: parent model ID, one-sentence hypothesis, exact param_change,
  status, and oos_expectancy_r. Naming convention: `{parent_id}_h{sequence}` (e.g.
  `pullback_m003_h01`). A passing hypothesis is promoted as the next sequential model ID
  (e.g. m004) into the active tier.
**Rationale:**
- Registry becomes a full audit trail, not just a winner list
- Lineage preserved via the `parent` field — every model traces back to its origin
- Failed experiments kept in the retired tier (same principle as failed spikes — negative
  results are institutional memory)
- Human-maintained: CLI never writes to the registry, eliminating accidental mutation
- Separation of concerns: hypothesis tier clearly distinguishes experiments from validated models

**Trace:** `config/strategies/pullback/model-registry.yaml`, `.worklogs/design/19-model-tuning-process.md`

---

## D-049: Overlay taxonomy — filter, bracket, risk, sizing (+ future groups)
**Date:** 2026-03-04
**Status:** CONFIRMED
**Context:** Overlay system started as strategy-level config modifications. Design discussion
  revealed overlays span multiple system layers with different composition semantics. "Strategy
  overlay" was too coarse — it conflated binary gates (filters) with value overrides (bracket/
  trade structure).
**Decision:** Seven overlay groups defined — filter (entry/exit gates), bracket (trade structure:
  entry trigger, stop, target, trailing), risk (ladder thresholds), sizing (r_percent, r_scale),
  universe/execution/regime (future). "Bracket" chosen over "parameter", "tuning", "entry/exit",
  "timing" — bracket is a domain term that precisely captures entry + stop + target as a unit.
**Rationale:**
- Filter and bracket have different composition semantics (additive vs. last-write-wins),
  justifying the split
- Risk and sizing are separate concerns: risk controls *when* to act (ladder state transitions),
  sizing controls *how much* to act (R values)
- Taxonomy established now so future overlay groups have a defined home
- Universe, execution, and regime groups named but not implemented — deferred to later stages

**Implementation note:** Only strategy-level overlays (a mix of filter + bracket) exist today.
  Risk/sizing overlays require extending overlay application logic to patch risk config fields.

**Trace:** `.worklogs/design/20-overlay-taxonomy.md`

---

## D-XXX: [Decision Title]
**Date:** YYYY-MM-DD
**Status:** CONFIRMED | SUPERSEDED | FLAGGED | ABANDONED
**Context:** [Why this decision was needed]
**Decision:** [What was decided]
**Rationale:**
- [Why this is the right choice]
- [Trade-offs considered]

**Alternative(s) considered:** [What else was on the table]
**Trace:** [File paths, config keys, or code references]
```
