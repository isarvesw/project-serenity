# Config Module

**Purpose:** YAML configuration loading and Pydantic validation — central config system for the entire application

---

## Components

**models.py** (211 LOC) — Pydantic models for all config sections
- `SerenityConfig` — Top-level config (aggregates all sections)
- `AccountConfig` — Initial equity, currency
- `PathsConfig` — Data directories, database path
- `RiskConfig` — R%, heat cap, cluster limits, kill switches, drawdown throttle
- `BacktestConfig` — Slippage, commissions, defaults
- `StrategyConfig` — Strategy parameters, stop/exit rules
- `UniverseConfig` — Universe filters
- `DataProviderConfig` — yfinance/Alpaca settings
- ... (and more)

**loader.py** (66 LOC) — YAML file loader
- `load_config(config_dir)` → `SerenityConfig`
- Reads all YAML files from `config/` directory
- Assembles into a single validated config object
- Validates via Pydantic (catches type errors, missing fields)

---

## Configuration Files

See: `config/` directory

```
config/
├── settings.yaml              # Account, paths, logging
├── risk.yaml                  # Risk management rules
├── backtest.yaml              # Backtest settings (slippage, commissions)
├── data_providers.yaml        # yfinance, Alpaca settings
├── universes/
│   └── swing_universe.yaml    # Universe filters
└── strategies/
    └── archive/               # Archived strategy configs
```

**Loader behavior:**
- Reads `*.yaml` at top level of each subdir
- Does NOT recurse into `archive/` subdirectories
- Validates all fields via Pydantic
- Raises error on missing required fields or type mismatches

---

## Tests

See: `tests/config/`
- Basic loader tests (validates YAML parsing)
- Pydantic validation tests (type checking, required fields)

---

## Usage

### Load Full Config

```python
from serenity.config.loader import load_config
from pathlib import Path

config = load_config(Path("config"))

# Access config sections
print(f"Initial equity: ${config.account.initial_equity:,.2f}")
print(f"R per trade: {config.risk.r_percent:.2%}")
print(f"Data directory: {config.paths.data_dir}")

# Get strategy configs
for name, strategy_config in config.strategies.items():
    print(f"{name}: {strategy_config.parameters}")
```

### Access Specific Sections

```python
# Risk config
risk_config = config.risk
print(f"Max heat: {risk_config.max_heat_r}R")
print(f"Cluster limits: {risk_config.cluster_limits}")

# Backtest config
backtest_config = config.backtest
print(f"Slippage: ${backtest_config.slippage.stocks.fixed_per_share}/share")

# Strategy configs
strategy_configs = config.strategies
for name, cfg in strategy_configs.items():
    if cfg.enabled:
        print(f"Enabled strategy: {name}")
```

---

## Architecture

### Loading Flow

```
config/
  ├── settings.yaml
  ├── risk.yaml
  ├── backtest.yaml
  ├── data_providers.yaml
  ├── universes/*.yaml
  └── strategies/*.yaml
         │
         ↓
   load_config(Path("config"))
         │
         ├─ Read YAML files
         ├─ Parse with pyyaml
         ├─ Validate with Pydantic
         ├─ Assemble sections
         ↓
   SerenityConfig(
     account=AccountConfig(...),
     risk=RiskConfig(...),
     backtest=BacktestConfig(...),
     strategies={"pullback": StrategyConfig(...)},
     universes={"swing": UniverseConfig(...)},
     ...
   )
```

### Pydantic Validation

Example from `RiskConfig`:

```python
class RiskConfig(BaseModel):
    r_percent: float = Field(gt=0, le=0.05)  # Must be > 0 and ≤ 5%
    max_heat_r: float = Field(gt=0)          # Must be > 0
    cluster_limits: ClusterLimits
    # ... (more fields)
```

**Benefits:**
- Type safety (catches `"5"` instead of `5.0`)
- Range validation (catches `r_percent: 0.15` = 15%, obviously wrong)
- Required field enforcement (missing `max_heat_r` raises error immediately)

---

## Config File Examples

### settings.yaml

```yaml
account:
  initial_equity: 10000.0
  currency: "USD"

paths:
  data_dir: "data"
  database_path: "data/serenity.db"
  output_dir: "output"

logging:
  level: "INFO"
  file: "logs/serenity.log"
```

### risk.yaml

```yaml
risk:
  r_percent: 0.01                    # 1% per trade
  max_heat_r: 5.0

  cluster_limits:
    max_per_strategy: 3
    max_per_sector: 3
    max_same_direction: 4

  drawdown_throttle:
    thresholds:
      - dd_pct: 10
        r_multiplier: 0.75
        heat_multiplier: 0.8
      - dd_pct: 15
        r_multiplier: 0.5
        heat_multiplier: 0.6
      - dd_pct: 25
        r_multiplier: 0.0
        heat_multiplier: 0.0

  kill_switches:
    expectancy:
      enabled: true
      rolling_window: 30
      min_expectancy_r: 0.0
    # ... (more kill switches)
```

---

## Related Modules

- **ALL modules** — Every module receives config via dependency injection
- **scripts/** — Load config at startup, pass to components
- **risk/** — Uses `RiskConfig`
- **backtest/** — Uses `BacktestConfig`
- **strategies/** — Each strategy receives its own `StrategyConfig`
- **data/** — Uses `DataProviderConfig`
