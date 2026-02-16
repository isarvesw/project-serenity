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

## Template for New Decisions

```markdown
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
