# Design: Config and Experiment Architecture

**Created:** 2026-03-03
**Status:** CONFIRMED — establishes naming conventions and lab pipeline
**Related:** `design/12-regime-as-risk-modifier.md`, `design/11-signal-pipeline-architecture.md`

---

## Core Insight

> **Not everything we backtest needs a name. More precisely: we should not be
> constrained in what we test because of a naming standard.**
>
> Fish line vs net — the lab needs a net.

Named strategy configs imply stability and promotion. Unnamed grid experiments
are disposable lab work. The naming standard applies only to what gets promoted,
not to what gets explored.

---

## The Three Layers of a Strategy "Run"

Any backtest is a composition of three independent layers:

```
Core signal config      What defines a valid setup?
    + Overlay(s)        How to stop, exit, filter — composable patches
    + Grid (optional)   Explore the parameter space — lab only
        ↓
Named config (v1, v2)   Promoted winner — goes to paper/live
```

These layers are orthogonal. A grid explores combinations of the other two.
An overlay can be applied to any strategy. A named config is just a frozen
point in this space that earned a name.

---

## Layer 1: Core Signal Config

Defines the strategy's identity — the entry signal logic:
- Which moving averages (single vs dual)
- Indicator gates (ADX, RSI, pullback detection rules)
- Entry trigger

**Does NOT include:** stop method, trailing, regime filter, position sizing.
Those are overlays or risk engine concerns.

**Naming:** only promoted configs get names. In the lab, configs are unnamed
(identified by grid run ID). When a winner is promoted:

```
pullback_v1.yaml   # single 100MA, pure price action
pullback_v2.yaml   # dual 50/100 MA + ADX + RSI gates
```

`v1`, `v2` are intentionally opaque — details live in the YAML description block,
not in the name. This avoids names that encode implementation details that will
change over time.

---

## Layer 2: Overlays

Reusable config patches applied on top of any core config. Strategy-agnostic —
the same overlay works for pullback, mean reversion, breakout.

### Directory structure

```
config/
└── overlays/
    ├── stops/
    │   ├── structure_stop.yaml      # stop below pullback low
    │   └── atr_stop.yaml            # 1.2× ATR below entry
    ├── exits/
    │   ├── fixed_r_2_5.yaml         # 2.5R target, no trailing
    │   └── trailing_2atr.yaml       # trailing at 2×ATR after 2.5R
    └── regime/
        ├── three_state_spyma.yaml   # SPY 200MA → risk scaling (see design/12)
        └── vix_gate.yaml            # VIX-based heat cap adjustment
```

### What an overlay looks like

```yaml
# config/overlays/stops/atr_stop.yaml
description: ATR-based stop — 1.2× ATR below entry price
stop_rules:
  method: atr_based
  atr_multiple: 1.2
  atr_period: 14
```

```yaml
# config/overlays/exits/trailing_2atr.yaml
description: Trailing stop activates after 2.5R target hit, trails at 2×ATR
exit_rules:
  use_trailing_stop: true
  trailing:
    atr_multiple: 2.0
    activate_after_r: 2.5
```

### Key constraint
Overlays work cleanly only if all strategies share the same config keys
for overlay-able dimensions (`stop_rules.*`, `exit_rules.*`, `risk_adjustments.*`).
This is a design constraint: standardize these key paths across all strategy configs.

### CLI application
```bash
# Named config + overlays for fine-tuning
python cli/backtest.py --strategy pullback_v1 \
    --overlay stops/atr_stop \
    --overlay regime/three_state_spyma

# Base config in a grid (overlays as axes — see Layer 3)
```

---

## Layer 3: Grid Configs (Lab Only)

Two grid types forming a coarse-to-fine pipeline:

### pullback_flatgrid (cast wide)

Exhaustive cross-product sweep. All combinations generated and run.
No conditional logic — simple, fast to implement, some redundant combos accepted.

```yaml
# config/strategies/pullback/pullback_flatgrid.yaml
name: pullback_flatgrid
strategy_class: PullbackStrategy
description: |
  Coarse parameter sweep — cast the net wide. Identifies which signal
  combinations and layers are worth pursuing. Results ranked by
  expectancy and profit factor. Winners feed pullback_focusgrid.

base:
  universe: liquid_sp500
  instrument_mode: stocks_only
  entry_rules:
    min_volume: 1000000
    max_spread_pct: 0.005
    avoid_earnings: true

axes:
  # Core signal
  parameters.ma_period: [90, 100, 110]
  parameters.use_dual_ma: [false, true]
  parameters.use_adx_filter: [false, true]
  parameters.use_rsi_filter: [false, true]

  # Stop overlay axis
  overlay.stop: [stops/atr_stop, stops/structure_stop]

  # Exit overlay axis
  overlay.exit: [exits/fixed_r_2_5, exits/trailing_2atr]

  # Regime overlay axis
  overlay.regime: [regime/three_state_spyma, none]

# ~192 combinations (3×2×2×2×2×2×2)
```

Each combination gets an experiment ID. Results land in:
`output/experiments/pullback_flatgrid/<run_date>/`
with a summary CSV ranking all combinations.

### pullback_focusgrid (drill in)

Targeted sweep anchored to promising signal combos from the flat grid.
Uses conditional groups to avoid redundant combos.
Explores sub-parameters (specific values of adx_min, ma_long_period, etc.)
on a narrowed search space.

```yaml
# config/strategies/pullback/pullback_focusgrid.yaml
name: pullback_focusgrid
strategy_class: PullbackStrategy
description: |
  Fine-grained sweep on combinations identified as promising in
  pullback_flatgrid. Explores sub-parameters and specific overlay
  variants. Narrower space, deeper resolution.

# Anchored base — only the winning signal combos from flatgrid
base:
  parameters.use_dual_ma: true      # anchored from flatgrid winner
  parameters.use_adx_filter: true   # anchored from flatgrid winner

axes:
  # Sub-parameters of winning signal
  parameters.ma_period: [95, 100, 105]
  parameters.ma_long_period: [90, 100, 110]
  parameters.adx_min: [18, 20, 25]

  # Specific overlay variants to test around the winner
  overlay.stop: [stops/atr_stop]           # winner from flatgrid
  overlay.exit: [exits/fixed_r_2_5, exits/trailing_2atr]
  overlay.regime: [regime/three_state_spyma]

# groups:  (conditional axes for conditional sub-params)
#   rsi_params:
#     when: {parameters.use_rsi_filter: true}
#     axes:
#       parameters.rsi_min: [35, 40, 45]
#       parameters.rsi_max: [48, 50, 55]
```

---

## The Lab → Promotion Pipeline

```
pullback_flatgrid       (~192 combos, coarse)
        ↓
  rank by expectancy + profit factor + drawdown
  identify top 10-20 combo clusters
        ↓
pullback_focusgrid      (~30-50 combos, targeted)
        ↓
  one or two clear winners emerge
        ↓
pullback_v1.yaml        (named, promoted to paper/live)
pullback_v2.yaml        (named, promoted to paper/live)
```

**Rules for promotion:**
- Must show positive expectancy across multiple date ranges (not just 2021–2024)
- Must have max drawdown within thesis limits (< 25%)
- Must have at least 30 trades (statistical significance)
- Gets a `v` number, no descriptive name — details live in the YAML `description:` block

---

## Directory Structure (full picture)

```
config/
├── overlays/                   ← shared, strategy-agnostic
│   ├── stops/
│   ├── exits/
│   └── regime/
├── strategies/                 ← or co-located in src/ (see housekeeping item)
│   └── pullback/
│       ├── pullback_flatgrid.yaml
│       ├── pullback_focusgrid.yaml
│       └── pullback_v1.yaml    ← promoted
├── universes/
│   └── liquid_sp500.yaml
└── risk/
    └── stage1.yaml
```

---

## What Gets Committed to Git

| Artifact | Committed? | Why |
|---|---|---|
| Grid config YAMLs | ✅ Yes | Documents the experiment design |
| Overlay YAMLs | ✅ Yes | Reusable, stable |
| Named config YAMLs (v1, v2) | ✅ Yes | Promoted, stable |
| Individual experiment results | ❌ No | Too large, lives in `output/` |
| Summary CSVs from grid runs | ✅ Optional | Useful reference, small |

---

## Open Items

- Grid runner implementation: needs a sweep executor that reads `axes:` and
  generates all combinations. Each combo instantiates a StrategyConfig,
  runs the backtest, writes results with experiment ID.
- Overlay merge logic: loader needs to deep-merge overlay patches onto base config.
- Conditional groups in focusgrid: nice-to-have, not required for flatgrid.
- CLI `--overlay` flag: not yet implemented.
