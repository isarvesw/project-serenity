# Architecture: Environment Model (Lab / Paper / Live)

**Date:** 2026-03-01
**Status:** CONFIRMED
**Decisions:** D-010, D-011, D-012
**Q&A:** [Q-005](../questions/Q-005-live-vs-lab-mode-design.md)

---

## Overview

Serenity operates in three environments with a promotion path:

```
Lab ──promote──▶ Paper ──promote──▶ Live
```

Each environment is a distinct runtime context. Strategy code is identical across all three — only configuration and infrastructure differ.

---

## Environment Matrix

| Dimension | Lab | Paper | Live |
|-----------|-----|-------|------|
| **Purpose** | Build, backtest, walk-forward, iterate | Dry run with real market data | Real money execution |
| **Default?** | Yes (always default) | Explicit `--paper` | Explicit `--live` + confirmation |
| **Data source** | Historical (Parquet/SQLite) | Real-time (shared feed) | Real-time (shared feed) |
| **Fill mechanism** | Backtest simulator | Broker paper API | Broker live API |
| **Portfolio state** | Virtual (isolated) | Paper account (isolated) | Real account (isolated) |
| **Risk params** | Relaxed (free to tweak) | Frozen (matches live) | Production |
| **Strategy params** | Free to tweak | Frozen (matches live) | Production |
| **Account** | Virtual ($100k etc.) | Broker paper account | Broker live account |
| **Deployment** | Local only | Local → Cloud later | Local → Cloud later |
| **Database** | SQLite | SQLite → PostgreSQL | SQLite → PostgreSQL |
| **Scheduler** | Manual / cron | cron → Prefect | cron → Prefect |

---

## Config Architecture

### Directory Layout

```
config/
├── base/                          # Shared across all environments
│   ├── settings.yaml              # Paths, logging, general settings
│   ├── risk.yaml                  # Base risk parameters
│   ├── data_providers.yaml        # Market data provider config
│   ├── backtest.yaml              # Backtest-specific settings
│   ├── strategies/                # Strategy definitions (one per strategy)
│   │   ├── swing_trend.yaml
│   │   ├── breakout.yaml
│   │   ├── mean_reversion.yaml
│   │   └── ...
│   └── universes/                 # Universe definitions
│       ├── swing_universe.yaml
│       └── positional_universe.yaml
│
└── environments/                  # Environment-specific overrides
    ├── lab.yaml                   # Lab: virtual account, relaxed risk
    ├── paper.yaml                 # Paper: broker paper account, production risk
    └── live.yaml                  # Live: broker live account, production risk
```

### Config Loading (Overlay Model)

```
Final Config = base/**  ←merge←  environments/{env}.yaml
```

1. Load all `base/` configs → SerenityConfig
2. Load `environments/{env}.yaml` → override dict
3. Deep-merge overrides onto base config
4. Result: environment-specific SerenityConfig

### Environment Override File Example

```yaml
# config/environments/lab.yaml
environment: lab

account:
  initial_equity: 100000        # Virtual account
  broker: null                  # No broker connection

risk:
  r_percent_override: null      # Use base risk.yaml as-is (free to tweak)

runner:
  safety_confirmation: false    # No confirmation needed
```

```yaml
# config/environments/paper.yaml
environment: paper

account:
  broker:
    provider: alpaca
    mode: paper
    endpoint: https://paper-api.alpaca.markets
    credentials_env: ALPACA_PAPER_KEY  # Read from env var, never in config

runner:
  safety_confirmation: false

# risk and strategy params: use base (frozen = same as live)
```

```yaml
# config/environments/live.yaml
environment: live

account:
  broker:
    provider: alpaca
    mode: live
    endpoint: https://api.alpaca.markets
    credentials_env: ALPACA_LIVE_KEY

runner:
  safety_confirmation: true     # MUST confirm before execution
  confirmation_message: "You are about to execute with REAL MONEY. Type 'CONFIRM' to proceed."

# risk and strategy params: use base (production values)
```

### Future Cloud Overlays

When paper/live move to cloud, add new overlay files:

```yaml
# config/environments/paper-cloud.yaml
environment: paper

account:
  broker:
    provider: alpaca
    mode: paper
    endpoint: https://paper-api.alpaca.markets
    credentials_env: ALPACA_PAPER_KEY

infrastructure:
  database: postgresql://user:pass@host:5432/serenity_paper
  data_cache: s3://serenity-data/paper/
  scheduler: prefect
```

Runner invocation: `python scripts/run.py --env paper-cloud`

No strategy code changes. No base config changes. Just a new overlay.

---

## Strategy Lifecycle

### Promotion Path

```
                    ┌─────────────────────────────────┐
                    │           STRATEGY CODE          │
                    │  src/serenity/strategy/foo.py    │
                    │  (identical across environments) │
                    └─────────────┬───────────────────┘
                                  │
              ┌───────────────────┼───────────────────┐
              ▼                   ▼                    ▼
         ┌─────────┐       ┌───────────┐       ┌───────────┐
         │   LAB   │       │   PAPER   │       │   LIVE    │
         │         │──────▶│           │──────▶│           │
         │ Iterate │promote│  Validate │promote│  Execute  │
         └─────────┘       └───────────┘       └───────────┘
```

### Strategy Config (in `base/strategies/`)

```yaml
# config/base/strategies/breakout.yaml
name: breakout
environment: lab              # Current promotion stage: lab | paper | live
enabled: true

parameters:
  lookback_period: 20
  volume_multiple: 1.5
  adx_threshold: 25.0
  # ... strategy-specific params

entry_rules:
  # ...
stop_rules:
  method: atr_multiple
  atr_multiple: 2.0
exit_rules:
  primary_target_r: 3.0
  trailing:
    method: atr
    atr_multiple: 1.0
    activate_after_r: 1.0
```

### Promotion Rules

**Lab → Paper:**
- Unit tests pass
- **Lab Validation complete:**
  - Backtest: Full historical run shows positive expectancy (>0.2R, >1.3 PF, <25% DD)
  - Walk-Forward: Rolling IS/OOS windows pass (OOS holds at 50-70% of IS)
  - Sensitivity Analysis: Parameters robust to ±20% variation
- Change `environment: paper` in strategy YAML

**Paper → Live:**
- **Paper Validation complete:**
  - Paper Trading: 1-3 months minimum with real-time data
  - Fills and behavior match backtest expectations
  - No unexpected drawdowns or edge cases
- Change `environment: live` in strategy YAML

### Runner Behavior by Environment

```
serenity lab backtest --strategy breakout       # Run backtest in lab
serenity lab walkforward --strategy breakout    # Run walk-forward in lab
serenity paper                                  # Run all paper strategies
serenity live                                   # Run all live strategies (requires confirmation)
```

The runner filters strategies by their `environment` field:
- `serenity lab` → runs strategies where `environment: lab` (or all, for backtest)
- `serenity paper` → runs strategies where `environment: paper`
- `serenity live` → runs strategies where `environment: live` (+ safety confirmation)

---

## Strategy Onboarding (Scaffold)

### Scaffold Script

```bash
python scripts/new_strategy.py --name earnings_momentum --type momentum
```

Generates:
1. `src/serenity/strategy/earnings_momentum.py` — class with TODOs
2. `config/base/strategies/earnings_momentum.yaml` — template with `environment: lab`
3. `tests/strategy/test_earnings_momentum.py` — test boilerplate

### Auto-Discovery (Replaces STRATEGY_CLASSES)

Instead of manual registration:

```python
# Current (manual):
STRATEGY_CLASSES = {
    "swing_trend": SwingTrend,
    "breakout": Breakout,
    ...
}

# New (auto-discovery):
# Registry scans src/serenity/strategy/ for Strategy subclasses
# Each strategy class declares its config name via class attribute or method
# Config loader matches strategy YAML `name` to discovered classes
```

---

## Cloud-Ready Design Constraints

These are constraints on ALL current and future code (D-012):

### 1. No Hardcoded Local Paths
```python
# Bad
data_dir = Path("/Users/me/data")

# Good
data_dir = config.settings.paths.data_dir  # From YAML config
```

### 2. Abstract Data Providers
```python
# Storage interface (already exists conceptually)
class DataStore(ABC):
    def store_bars(self, symbol, bars): ...
    def load_bars(self, symbol, start, end): ...

# Implementations:
class LocalParquetStore(DataStore): ...    # Current
class S3ParquetStore(DataStore): ...       # Future cloud
class PostgreSQLStore(DataStore): ...      # Future cloud
```

### 3. Abstract Broker Interface
```python
class Broker(ABC):
    def submit_order(self, order) -> Fill: ...
    def get_positions(self) -> list[Position]: ...
    def get_account(self) -> AccountInfo: ...

# Implementations:
class BacktestBroker(Broker): ...          # Lab (current FillSimulator)
class AlpacaPaperBroker(Broker): ...       # Paper
class AlpacaLiveBroker(Broker): ...        # Live
```

### 4. Stateless Engine
- Engine reads config + data → produces results
- All state persisted to database (SQLite now, PostgreSQL later)
- No in-memory-only state that can't be reconstructed
- Engine can be stopped and restarted without data loss

---

## Implementation Priority

**Now (this session):**
1. Restructure `config/` → base + environments layout
2. Add `environment` field to StrategyConfig
3. Update config loader for overlay merging
4. Auto-discovery replacing STRATEGY_CLASSES
5. Build scaffold script
6. Migrate existing strategies to new structure

**Later (when needed):**
- Paper runner (needs broker API integration)
- Live runner (needs broker API + safety checks)
- Cloud overlays (needs infrastructure setup)
- Abstract broker interface (needs broker selection)

---

## Diagram: Full System with Environments

```
                    ┌──────────────────────────────────────────────┐
                    │              config/base/                     │
                    │  strategies/ │ risk.yaml │ settings.yaml      │
                    └──────────┬───────────────────────────────────┘
                               │
                    ┌──────────▼───────────────────────────────────┐
                    │         config/environments/{env}.yaml        │
                    │  account │ broker │ infrastructure │ safety   │
                    └──────────┬───────────────────────────────────┘
                               │
                    ┌──────────▼───────────────────────────────────┐
                    │              Config Loader                    │
                    │  base/** ←merge← environment overlay         │
                    └──────────┬───────────────────────────────────┘
                               │
              ┌────────────────┼────────────────────┐
              ▼                ▼                     ▼
        ┌───────────┐   ┌───────────┐        ┌───────────┐
        │  Lab      │   │  Paper    │        │  Live     │
        │           │   │           │        │           │
        │ Backtest  │   │ Paper     │        │ Live      │
        │ Engine    │   │ Broker    │        │ Broker    │
        │           │   │           │        │           │
        │ Historical│   │ Real-time │        │ Real-time │
        │ Data      │   │ Data      │        │ Data      │
        └─────┬─────┘   └─────┬─────┘        └─────┬─────┘
              │               │                     │
              ▼               ▼                     ▼
        ┌───────────┐   ┌───────────┐        ┌───────────┐
        │ Analytics │   │ Analytics │        │ Analytics │
        │ + Reports │   │ + Alerts  │        │ + Alerts  │
        └───────────┘   └───────────┘        └───────────┘
```
