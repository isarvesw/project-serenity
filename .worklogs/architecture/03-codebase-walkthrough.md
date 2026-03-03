# Serenity Codebase Walkthrough

**Created:** 2026-03-01
**Purpose:** High-level map of every module, what it does, how the pieces connect, and what's boilerplate vs. real logic.

---

## At a Glance

```
src/serenity/          ~4,200 LOC across 30 modules
├── core/              Foundation: enums, models, events, time utils
├── config/            YAML loading + Pydantic validation
├── data/              Fetch → Clean → Store → Serve pipeline
├── signals/           Post-strategy signal filtering (regime, volatility)
├── strategy/          Strategy base class + registry (implementations archived)
├── risk/              6-step risk pipeline (sizing, heat, kill switches)
├── backtest/          Event-driven engine + metrics + walk-forward
├── universe/          Config-driven stock universe filtering
├── analytics/         Performance reports + charts (matplotlib)
├── journal/           Trade logging to SQLite
└── execution/         Empty — reserved for future broker integration

scripts/               ~550 LOC, 3 CLI entry points
tests/                 ~6,800 LOC, 230+ tests, 80% coverage
config/                YAML files (settings, risk, backtest, data providers, strategies, universes)
```

---

## Module-by-Module

### 1. `core/` — Foundation Layer

The bottom of the dependency tree. Everything else imports from here.

| File | LOC | What It Does |
|------|-----|-------------|
| `enums.py` | 37 | Direction, ExitReason, OrderType, PositionStatus, SignalStrength |
| `models.py` | 70 | Frozen dataclasses: Bar, Signal, Position, Trade, Order |
| `events.py` | 31 | Event types for the backtest loop: MarketEvent, SignalEvent, OrderEvent, FillEvent |
| `time_utils.py` | 125 | US market calendar — trading days, holidays, next/previous day helpers |

**Pattern:** All models are frozen (immutable) dataclasses. This is a deliberate choice — trade objects don't mutate after creation.

**Boilerplate level:** Low. `enums.py` and `events.py` are thin, but `time_utils.py` has real logic (holiday calendar computation).

---

### 2. `config/` — Configuration System

| File | LOC | What It Does |
|------|-----|-------------|
| `models.py` | 211 | Pydantic models for every config section (account, risk, strategy, backtest, etc.) |
| `loader.py` | 66 | Reads YAML files from `config/` dir, assembles into a single `SerenityConfig` object |

**How it works:** `load_config(Path("config"))` reads:
- `settings.yaml` → account, paths, logging
- `risk.yaml` → risk params, kill switches, drawdown throttle
- `backtest.yaml` → slippage, commissions, walk-forward windows
- `data_providers.yaml` → yfinance/alpaca settings
- `strategies/*.yaml` → one `StrategyConfig` per file (currently empty — all archived)
- `universes/*.yaml` → universe filter definitions

**Key detail:** The loader only globs `*.yaml` at the top level of each subdir — it doesn't recurse into `archive/`. That's why archived configs are invisible.

**Boilerplate level:** `models.py` is mostly Pydantic field definitions — structural but important. `loader.py` is straightforward glue.

---

### 3. `data/` — Data Pipeline

This is the largest module by responsibility. The flow is: **Fetch → Clean → Store → Serve**.

| File | LOC | What It Does |
|------|-----|-------------|
| `providers/base.py` | 37 | Abstract `DataProvider` interface (fetch_daily_bars, fetch_multiple) |
| `providers/yfinance_provider.py` | 112 | Yahoo Finance implementation with rate limiting, retries, normalization |
| `cleaning.py` | 145 | 6-check quality pipeline (gaps, negatives, volume, OHLC consistency, adjustment, staleness) |
| `storage.py` | 222 | Dual storage: Parquet for OHLCV bars, SQLite for metadata + trades + snapshots |
| `serving.py` | 100 | `DataService` — unified API that stitches provider + cleaner + store together |

**Data flow:**
```
yfinance API  →  YFinanceProvider.fetch_daily_bars()
                        ↓
              DataCleaner.validate_and_clean()     ← 6 quality checks
                        ↓
              DataStore.write_bars()                ← Parquet file per symbol
                        ↓
              DataService.get_bars(symbol, start, end)   ← query interface
```

**Storage layout:**
- `data/clean/daily/{SYMBOL}.parquet` — OHLCV bars (one file per symbol)
- `data/serenity.db` — SQLite with tables: market_data_meta, trades, positions, portfolio_snapshots, strategy_metrics, kill_switch_events

**Boilerplate level:** `providers/base.py` is pure interface. `yfinance_provider.py` has real fetch/retry logic. `cleaning.py` is all real validation. `storage.py` has schema DDL + CRUD — necessary but somewhat mechanical. `serving.py` is thin orchestration.

---

### 4. `signals/` — Signal Filtering

| File | LOC | What It Does |
|------|-----|-------------|
| `models.py` | 31 | `MarketContext` dataclass (VIX level, market trend, SPY position) |
| `filters.py` | 100 | `SignalPipeline` — post-strategy filters (regime filter, volatility filter) |

**What it does:** After a strategy emits signals, the pipeline can suppress them based on market regime (don't go long in bear markets) or volatility (don't trade when VIX > 30).

**Current status:** Built but not wired into the backtest loop yet. The backtest engine calls strategies directly and feeds signals to the risk engine without passing through the signal pipeline. This is a future integration point.

**Boilerplate level:** Small module, mostly real logic.

---

### 5. `strategy/` — Strategy Framework

| File | LOC | What It Does |
|------|-----|-------------|
| `base.py` | 53 | Abstract `Strategy` class — the interface every strategy must implement |
| `registry.py` | 75 | `StrategyRegistry` singleton — register/lookup strategies by name |
| `__init__.py` | 0 | Empty |
| `archive/` | — | 3 archived strategies (SwingTrend, Breakout, MeanReversion) |

**Strategy interface** (`base.py`):
```python
class Strategy(ABC):
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def compute_signals(self, data: dict[str, DataFrame], as_of_date: date) -> list[Signal]: ...

    @property
    @abstractmethod
    def required_lookback_days(self) -> int: ...
```

Every strategy receives a dict of `{symbol: DataFrame}` with OHLCV history up to `as_of_date`, and returns a list of `Signal` objects. The backtest engine doesn't know or care what indicators or logic the strategy uses internally.

**Registry** (`registry.py`): Singleton that maps strategy names to instances. Has `register()`, `get()`, `list_strategies()`, `get_enabled()`. Currently not used by the backtest runner (which uses the `STRATEGY_CLASSES` dict in the script instead). D-011 plans to replace both with auto-discovery.

**Archived strategies** (for reference, not active):
- `swing_trend.py` (252 lines): Trend MA + pullback + RSI + bullish reversal candle
- `breakout.py` (231 lines): N-day high breakout + volume + ADX trend filter
- `mean_reversion.py` (228 lines): RSI oversold + below Bollinger Band + above 200 MA

Each follows the same internal pattern:
1. `_prepare_dataframe()` — slice data to lookback window
2. `_compute_indicators()` — add TA columns via pandas-ta
3. `_check_entry()` — evaluate entry conditions on latest bar
4. `_calculate_stop/target()` — ATR-based stops, R-multiple targets
5. `compute_signals()` — loop symbols, call the above, emit Signal objects

**Boilerplate level:** `base.py` is pure interface (low boilerplate, high importance). `registry.py` is utility code. The archived strategies are ~40% indicator setup / ~60% real entry/exit logic.

---

### 6. `risk/` — Risk Management Engine

| File | LOC | What It Does |
|------|-----|-------------|
| `engine.py` | 246 | Central 6-step risk evaluation pipeline |
| `exposure.py` | 117 | Portfolio exposure tracking (heat, clusters by strategy/sector/direction) |
| `position_sizer.py` | 91 | R-based position sizing: `shares = equity × r_percent / risk_per_share` |
| `kill_switch.py` | 172 | 3 circuit breakers: negative expectancy, max drawdown, low profit factor |

**The 6-step pipeline** (every signal passes through all 6):
```
Signal arrives
  → Step 1: Kill switch check (is this strategy halted?)
  → Step 2: Drawdown throttle (reduce R% and heat cap based on current DD)
  → Step 3: Volatility adjustment (no-op in Phase 1)
  → Step 4: Cluster limits (max 3 per strategy, 3 per sector, 4 same direction)
  → Step 5: Heat cap (total open risk ≤ 5R of equity)
  → Step 6: Position sizing (calculate shares)
  → Output: RiskDecision(approved=True/False, shares, risk_amount, rejection_reason)
```

**Drawdown throttle levels:**
| Drawdown | R per Trade | Max Heat |
|----------|------------|----------|
| 0–10% | 1.0% | 5R |
| 10–15% | 0.75% | 4R |
| 15–20% | 0.5% | 3R |
| 25%+ | 0% (halt) | 0R |

**Kill switches** (halt a strategy if any trigger):
1. Rolling 30-trade expectancy ≤ 0R
2. Drawdown > 1.5× baseline (15%)
3. Rolling 20-trade profit factor < 1.1

**Boilerplate level:** Very low — this is almost entirely real logic. The risk engine is the system's safety net.

---

### 7. `backtest/` — Backtesting Engine

| File | LOC | What It Does |
|------|-----|-------------|
| `engine.py` | 400+ | Event-driven backtest loop + portfolio state management |
| `metrics.py` | 179 | Performance metrics from trades + equity curve |
| `simulator.py` | 106 | Order fill simulation (slippage at next-bar open) |
| `walk_forward.py` | 208 | Rolling IS/OOS window testing |

**The daily loop** (`engine.py`):
```
for each trading day:
    1. Check exits    — scan open positions for stop/target/trailing hits
    2. Fill orders    — fill yesterday's pending orders at today's open + slippage
    3. Get signals    — run each strategy's compute_signals()
    4. Risk evaluate  — pass signals through RiskEngine.evaluate()
    5. Create orders  — approved signals become pending orders
    6. Update state   — recalculate equity = cash + sum(position values)
    7. Snapshot       — record daily equity, heat, drawdown
```

**Fill simulation** (`simulator.py`):
- Fills at next bar's open price ± slippage ($0.02/share fixed)
- Rejects if fill price falls outside bar's high/low range
- Commission model: zero (Phase 1)

**Metrics** (`metrics.py`): Calculates everything from the trade list + equity curve — win rate, expectancy R, profit factor, Sharpe, max drawdown, per-strategy breakdown.

**Walk-forward** (`walk_forward.py`): Rolling windows (2yr in-sample / 1yr out-of-sample, 6mo step). Runs a fresh backtest per window. Computes degradation ratio (OOS expectancy / IS expectancy).

**Boilerplate level:** `engine.py` is the core of the system — dense, real logic. `metrics.py` is formula-heavy but straightforward. `simulator.py` is small and focused. `walk_forward.py` is mostly orchestration around the engine.

---

### 8. `universe/` — Universe Builder

| File | LOC | What It Does |
|------|-----|-------------|
| `builder.py` | 131 | Filter stocks from a base list using config-driven criteria |

Applies filters (market cap, volume, price) to a hardcoded S&P 500 sample list. Uses `DataService` to check actual data availability.

**Boilerplate level:** Moderate — the hardcoded stock list is ~50% of the file.

---

### 9. `analytics/` — Reporting & Charts

| File | LOC | What It Does |
|------|-----|-------------|
| `reports.py` | 63 | Text-format performance report (CLI output) |
| `charts.py` | 400+ | Matplotlib charts: equity curve, drawdown, R-distribution |

**Boilerplate level:** `reports.py` is mostly string formatting. `charts.py` is mostly matplotlib configuration — functional but boilerplate-heavy.

---

### 10. `journal/` — Trade Journal

| File | LOC | What It Does |
|------|-----|-------------|
| `journal.py` | 68 | Buffer trades in memory, flush to SQLite via DataStore |

Thin wrapper around `DataStore.save_trades()` with an in-memory buffer.

**Boilerplate level:** High — it's a thin adapter.

---

### 11. `execution/` — Broker Execution (Empty)

Reserved for future live/paper trading. Will contain broker adapters (Alpaca, etc.) that implement a common execution interface.

---

## Scripts

| File | LOC | What It Does |
|------|-----|-------------|
| `backtest_run.py` | 319 | Main CLI: load config → resolve strategies → ingest data → run backtest → print report + charts |
| `ingest_data.py` | 214 | Data ingestion CLI: fetch from yfinance → clean → store locally |
| `diagnose_strategy.py` | 21 | Stub — will be rewritten for next strategy |

**`backtest_run.py`** is the primary entry point. Key detail: it has an empty `STRATEGY_CLASSES = {}` dict that maps config names to strategy classes. New strategies get registered here (or via auto-discovery per D-011).

---

## Config Files

| File | What It Controls |
|------|-----------------|
| `config/settings.yaml` | Account (equity, currency), paths (data dirs, DB), logging level |
| `config/risk.yaml` | R%, heat cap, cluster limits, drawdown throttle, kill switches |
| `config/backtest.yaml` | Slippage model, commissions, date defaults, walk-forward windows |
| `config/data_providers.yaml` | yfinance (enabled, rate limit), alpaca (disabled, API key env vars) |
| `config/universes/swing_universe.yaml` | Universe filters: $2B+ market cap, 1M+ volume, $10+ price, S&P 500 base |
| `config/strategies/` | **Empty** — all strategy configs archived |
| `config/strategies/archive/` | 9 archived strategy YAML files (swing_trend variants, breakout variants, mean_reversion) |

**Strategy YAML structure** (template for new strategies):
```yaml
name: strategy_name
enabled: true
universe: swing_universe
instrument_mode: stocks_only
parameters:
  # Strategy-specific indicator params
stop_rules:
  method: atr_multiple
  atr_multiple: 1.2
exit_rules:
  primary_target_r: 2.5
```

---

## How Data Flows Through a Backtest

```
                    config/
                      │
            load_config()
                      │
                      ▼
              SerenityConfig
              ╱     │     ╲
             ╱      │      ╲
    Strategy     RiskEngine   BacktestEngine
    configs      config       config
       │            │            │
       ▼            ▼            ▼
  Strategy()    RiskEngine()  BacktestEngine(strategies, risk_engine, fill_sim)
                                  │
                    DataService.get_multi_bars()
                                  │
                                  ▼
                          engine.run(data, start, end)
                                  │
                     ┌────────────┴────────────┐
                     │    Daily Loop (per date) │
                     │                          │
                     │  1. Check exits           │
                     │  2. Fill pending orders    │
                     │  3. strategy.compute_signals()
                     │  4. risk_engine.evaluate() │
                     │  5. Create orders          │
                     │  6. Update equity          │
                     └────────────┬────────────┘
                                  │
                                  ▼
                          BacktestResult
                          ╱           ╲
                 format_metrics()   plot_charts()
```

---

## What's Boilerplate vs. Real Logic

| Category | Modules | Character |
|----------|---------|-----------|
| **Core logic** | `risk/engine.py`, `backtest/engine.py`, `data/cleaning.py`, `strategy/base.py` | Dense decision-making, state management, validation |
| **Formula/computation** | `risk/position_sizer.py`, `risk/kill_switch.py`, `backtest/metrics.py`, `core/time_utils.py` | Math and calculations — focused, testable |
| **Plumbing** | `config/loader.py`, `data/serving.py`, `journal/journal.py`, `strategy/registry.py` | Wiring components together, thin orchestration |
| **Structural** | `config/models.py`, `core/models.py`, `core/enums.py`, `core/events.py` | Type definitions — essential but declarative |
| **Presentation** | `analytics/reports.py`, `analytics/charts.py` | String formatting and matplotlib config |
| **I/O** | `data/storage.py`, `data/providers/yfinance_provider.py` | External system interaction (DB, API) |
| **Scripts** | `backtest_run.py`, `ingest_data.py` | CLI arg parsing + module orchestration |

---

## Key Architectural Decisions

1. **Immutable models** — Bar, Signal, Position, Trade, Order are frozen dataclasses. No mutation after creation.
2. **Strategy as pure function** — `compute_signals(data, date) → list[Signal]`. No side effects, no state.
3. **Risk gates every trade** — Every signal must pass 6 checks before becoming an order. No bypass.
4. **Next-bar execution** — Signals on day N become orders filled at day N+1 open. No look-ahead.
5. **Config-driven everything** — Strategy params, risk thresholds, backtest settings all in YAML. Code reads config via DI.
6. **Dual storage** — Parquet for fast bulk reads (backtesting), SQLite for structured queries (trades, snapshots).

---

## Test Coverage Map

| Module | Tests | Coverage | File |
|--------|-------|----------|------|
| data/yfinance | 26 | 100% | `tests/data/test_yfinance_provider.py` |
| data/cleaning | 26 | 99% | `tests/data/test_cleaning.py` |
| data/storage | 28 | 100% | `tests/data/test_storage.py` |
| data/serving | 24 | 100% | `tests/data/test_serving.py` |
| risk/engine | 18 | 86% | `tests/risk/test_engine.py` |
| backtest/engine | 12 | 86% | `tests/backtest/test_engine.py` |
| backtest/walk_forward | 30 | 100% | `tests/backtest/test_walk_forward.py` |
| analytics/reports | 22 | 100% | `tests/analytics/test_reports.py` |
| analytics/charts | 16 | 97% | `tests/analytics/test_charts.py` |
| universe/builder | 15 | 98% | `tests/universe/test_builder.py` |
| journal | 21 | 100% | `tests/journal/test_journal.py` |
| integration | 8 | — | `tests/integration/test_end_to_end.py` |
| **Active total** | **~246** | **80%** | |
| *Archived strategies* | *~66* | *96%* | *tests/strategy/archive/* |

---

## Dependencies (from pyproject.toml)

**Runtime:** pandas, polars, numpy, pyyaml, pydantic, yfinance, pandas-ta, pyarrow, matplotlib, plotly
**Dev:** pytest, pytest-cov, ruff
