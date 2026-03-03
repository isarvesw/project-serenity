# Q-005: Live vs Lab Mode Design

**Date:** 2026-03-01
**Status:** ANSWERED — synthesis below
**Context:** System needs two modes — Lab (draft/build/test/paper) and Live (real money). Need to decide how to organize code, config, and strategy lifecycle before onboarding more strategies.

---

## Q1: Strategy Lifecycle in Lab

A strategy goes through stages before it reaches live. What stages do you envision?

**Option A: Linear pipeline**
```
Draft → Backtest → Walk-Forward → Paper Trade → Live
```

**Option B: Simplified (current-friendly)**
```
Backtest → Paper Trade → Live
```

**Option C: Gate-based with explicit promotion**
```
Lab/Draft → Lab/Validated (passes backtest criteria) → Paper → Live
```
Each gate has explicit criteria (min trades, positive expectancy, etc.) before promotion.

**Answer:**
Option A seems good.
---

## Q2: Config Separation

How should configs differ between lab and live?

**Option A: Separate config directories**
```
config/
├── lab/          # Lab-specific overrides (relaxed risk, test universes)
│   ├── risk.yaml
│   └── strategies/
├── live/         # Production configs (real risk, real universes)
│   ├── risk.yaml
│   └── strategies/
└── shared/       # Common configs (settings, data providers)
```

**Option B: Single config with mode flag per strategy**
```yaml
# config/strategies/breakout.yaml
name: breakout
mode: lab          # lab | paper | live
enabled: true
```
Runner filters strategies by mode.

**Option C: Environment overlay**
```
config/
├── base/         # Default configs
└── overrides/
    ├── lab.yaml  # Overrides for lab mode
    └── live.yaml # Overrides for live mode
```

**Answer:**
- option C seems like a good idea for now, but want to revisit this later.
- there should be clear seperation of live vs lab config, things should be accidently set to live, that's crucial..
- it will promotion model rather than different mode with different rules
- lab -> paper -> live is the natural promotion route, strategy, risk, heat parameters should ideally stay the same at least in paper and live.. lab is where we can do all sorts of tweaks.. and ofc some configs like account details will be different for each environment
---

## Q3: What Does "Lab" Actually Include?

When you say lab mode should support "draft, build, test, and dry run in paper trading" — should all of that be one mode, or do you see sub-modes?

**Option A: Lab is one mode** — everything from backtesting to paper trading lives under "lab". The runner just has different commands (`backtest`, `paper`, `walkforward`).

**Option B: Lab has sub-modes** — Lab/Backtest and Lab/Paper are distinct, with different configs and behaviors (paper connects to a broker API for simulated fills, backtest uses historical data).

**Answer:**
- looks like lab -> paper -> live is a better model than lab/ live. provide your suggestions
---

## Q4: Strategy Onboarding Workflow

When we add a new strategy, what's the workflow you want?

**Option A: Config-first**
1. Create `config/strategies/new_strategy.yaml` with `mode: lab`
2. Implement `src/serenity/strategy/new_strategy.py`
3. Write tests
4. Run backtests, iterate
5. Promote to paper/live by changing config

**Option B: Strategy template/scaffold**
1. Run `python scripts/new_strategy.py --name earnings_momentum`
2. Generates: strategy file, config yaml, test file (all boilerplate)
3. Fill in the logic
4. Test → backtest → promote

**Option C: Just code it** (current approach)
1. Write the strategy file manually
2. Add config yaml manually
3. Register in backtest_run.py STRATEGY_CLASSES
4. No formal promotion — just enable/disable

**Answer:**
option B looks fitting, auto generate the config files (like forms for me to fill), processing engine should remain same imo, which will read the configs and do further processing, what do you think?
---

## Q5: How Many Strategies Are You Planning?

This affects whether we need a registry/catalog system or if the current flat file approach works.

**Option A: 5-8 strategies** — Current flat structure works fine
**Option B: 10-20 strategies** — Need a strategy catalog, possibly grouped by type (trend, mean-rev, momentum, etc.)
**Option C: 20+** — Need a plugin system with auto-discovery

**Answer:**
5-8
---

## Q6: Should Lab Strategies Be Isolated from Live?

When lab and live coexist, should they share data and risk state?

**Option A: Fully isolated** — Lab has its own portfolio state, equity tracking, risk limits. No interference with live.

**Option B: Shared data, separate risk** — Both read from the same market data, but portfolio/risk state is independent.

**Option C: Shared everything** — Lab strategies just don't execute real orders. They share risk state so you can see total exposure (lab + live).

**Answer:**
Ideally Fully-Isolated, but shall be enhanced to reuse the data to save api cost.

---
---

# Synthesis & Recommendations

## Three-Environment Model

Based on answers, the system has **three environments** with a promotion path:

```
Lab → Paper → Live
```

These are not "modes" of one system — they are distinct environments with a **promotion model** where a strategy graduates forward.

### Environment Definitions

| | **Lab** | **Paper** | **Live** |
|---|---------|-----------|----------|
| **Purpose** | Draft, build, backtest, walk-forward, iterate | Dry run with real market data, simulated fills | Real money, real orders |
| **Data** | Historical (stored Parquet/SQLite) | Real-time market data (shared with Live) | Real-time market data |
| **Fills** | Simulated (backtest engine) | Simulated (broker paper API) | Real (broker live API) |
| **Portfolio** | Isolated (virtual equity) | Isolated (paper equity) | Isolated (real equity) |
| **Risk state** | Independent (can be relaxed for experiments) | Matches Live config | Production config |
| **Params** | Free to tweak | Frozen (must match what will go live) | Frozen |
| **Account** | Virtual ($100k etc.) | Broker paper account | Broker live account |

### Key Principle: Safety by Default

The user's concern about accidental live execution is critical. The design should make it **impossible to accidentally run in live mode**:

- Live requires an explicit `--live` flag AND a confirmation prompt
- Live config is never the default — Lab is always default
- Strategy YAML carries an `environment: lab` field; promoting to `paper` or `live` is an explicit act
- No shared risk state between environments

### Promotion Flow

```
Lab                          Paper                        Live
─────────────────────────    ─────────────────────────    ──────────────
1. Implement strategy        4. Deploy to paper account   6. Promote to live
2. Unit tests pass           5. Run for N days/weeks      7. Monitor
3. Backtest + walk-forward      Verify fills, behavior
   meet criteria                Match backtest expectations
```

**Promotion is a config change** — the strategy code stays the same. What changes:
- `environment` field in strategy YAML (lab → paper → live)
- Account/broker settings (from environment-specific config)
- Risk params should be **frozen** at paper stage (same as live)

### Config Structure (Recommended)

```
config/
├── base/                    # Shared defaults
│   ├── settings.yaml        # Paths, logging
│   ├── data_providers.yaml  # Market data config
│   └── strategies/          # Strategy definitions (parameters, rules)
│       ├── swing_trend.yaml
│       ├── breakout.yaml
│       └── mean_reversion.yaml
│
├── environments/
│   ├── lab.yaml             # Lab overrides: virtual account, relaxed risk, backtest settings
│   ├── paper.yaml           # Paper overrides: paper broker account, production risk
│   └── live.yaml            # Live overrides: live broker account, production risk
│
└── risk.yaml                # Base risk config (shared, but overridable per environment)
```

**How it works:**
- `base/` configs are always loaded
- Environment file overlays on top (overrides account, risk relaxation, broker settings)
- Strategy YAMLs in `base/strategies/` carry an `environment: lab|paper|live` field to track where each strategy currently lives
- Runner loads: `base/**` → merge with `environments/{env}.yaml`

This gives clear separation (Q2 concern) while keeping strategy definitions in one place (no duplication between lab/live dirs).

### Strategy Onboarding (Scaffold)

A `scripts/new_strategy.py` scaffold that generates:
1. `src/serenity/strategy/{name}.py` — strategy class with TODOs for entry/exit logic
2. `config/base/strategies/{name}.yaml` — config template with `environment: lab` and parameter placeholders
3. `tests/strategy/test_{name}.py` — test boilerplate with helper functions

The processing engine (backtest runner, future paper/live runner) reads configs and auto-discovers strategies — no manual registration in STRATEGY_CLASSES needed.

### What This Means for Current Code

Changes needed:
1. **Restructure `config/`** → base + environments layout
2. **Add `environment` field** to StrategyConfig model
3. **Update config loader** to support base + overlay merging
4. **Auto-discovery** — replace STRATEGY_CLASSES dict with registry that scans strategy module
5. **Build scaffold script** — `scripts/new_strategy.py`
6. **Move existing strategies** into new config structure
7. **Add safety checks** — runner refuses to execute `live` without explicit flag + confirmation

Paper and Live runners are future work (need broker integration). Lab is what we build now.

### Cloud Deployment (Follow-up)

**Q:** Can this architecture yield to running paper/live in a cloud environment later?

**A:** Yes — cleanly. The overlay model separates *what* runs from *where* it runs:
- Lab stays local (workbench, fast iteration)
- Paper/Live move to cloud by swapping environment overlay (e.g., `paper-cloud.yaml`)
- Strategy code, risk params, base configs remain identical
- Infrastructure differences (SQLite→PostgreSQL, cron→Prefect, Parquet→S3) live in the overlay

**Design constraints to preserve now (not build):**
1. No hardcoded local paths in strategy/engine code — config-driven
2. DataProvider abstraction already exists — cloud just adds backends
3. Broker interface designed as abstract from day one
4. Stateless engine — reads config + data, produces results, no local-only state

**Status:** CONFIRMED — noted as architectural constraint in `architecture/02-environment-model.md`