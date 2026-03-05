# Design Note 15: ML Optimization and Analysis

**Date:** 2026-03-04
**Status:** DESIGN — not yet scheduled for implementation
**Context:** Discussion following pullback_v3 grid sweep, walk-forward validation, and 2024/2025 OOS results.

---

## Background

After completing the flatgrid → focusgrid pipeline for pullback_v3 and validating it OOS,
the question arose: can we attack parameter optimization and signal analysis more like an
ML experiment? Three levels were identified, with different complexity/risk profiles.

---

## Level 1: Bayesian Parameter Optimization

### What it is
Replace (or complement) the focusgrid with Bayesian optimization — an algorithm that builds
a probabilistic model of the objective function and focuses trials on promising regions.
Library: **Optuna** (most mature, well-documented, easy to integrate).

### How it differs from grid sweep

| | Grid Sweep | Bayesian (Optuna) |
|---|---|---|
| Search | Exhaustive enumeration | Intelligent, model-guided |
| Parameter space | Discrete values you specify | Continuous ranges |
| Trials needed | All combos (144+) | ~50-100 regardless of space size |
| Landscape insight | Full map of all combos | Optimum point + surrogate model |
| Interpretability | High — you see everything | Lower — algorithm decides what to try |
| Scales with axes | Exponentially | Linearly |

### Proposed pipeline

```
flatgrid (always first — landscape mapping)
    +
Bayesian (same parameter space, parallel run)
    │
    └── cross-interpret results
        - Agreement → high confidence in winner
        - Disagreement → investigate (Bayesian overfit vs grid missed local optimum)
        → promote winner
```

**Key insight:** flatgrid and Bayesian are complementary, not alternatives. Run both in
parallel — flatgrid maps the landscape and reveals structural insights (e.g. "ADX always
hurts"), Bayesian finds the precise optimum. They answer different questions.

### When to use each
- **New strategy**: flatgrid first — you need to understand the landscape before optimizing
- **Annual re-optimization**: flatgrid + Bayesian in parallel on fresh data (e.g. rolling 3-year IS window)
- **Fine-tuning a known strategy**: Bayesian alone is sufficient once landscape is understood

### Integration point
`cli/grid_runner.py` → add `cli/bayes_runner.py` (or `--mode bayesian` flag in grid runner).
The objective function is already defined: `BacktestEngine.run()` → `metrics.expectancy_r`
with constraints (DD < 35%, trades > 30).

### Complexity: **Low**
Optuna drops into the existing grid runner loop. The backtest engine is already the
evaluation function. Main work: define the parameter search space (continuous ranges),
define the objective + constraints, add a results summary similar to the grid runner output.

---

## Level 2: Feature Importance Analysis (Random Forest)

### What it is
Use a machine learning model (Random Forest or gradient boosting) to answer: **which
features at trade entry actually predict whether a trade will be profitable?**

This is an **analysis tool**, not a signal generator. The rule-based strategy remains
unchanged — ML is used to validate and understand what drives edge.

### The question being answered
> Given what we know at entry (RSI value, distance from MA, ATR, regime, sector, time of
> year, market breadth, etc.), which features are actually predictive of hitting target_r=3.0?

### Feature candidates at entry

**Price/indicator features:**
- RSI value (not just the 40-50 binary — the actual value)
- Price distance from MA (as % or ATR multiples)
- ATR percentile (is vol high or low vs recent history?)
- Consecutive down days count
- Volume ratio (entry day vs 20-day avg)
- Distance from 52-week high/low

**Regime/context features:**
- SPY regime state (BULL/NEUTRAL/BEAR)
- VIX level at entry
- Month of year (seasonality)
- Days since last sector correction

**Strategy-generated features:**
- Stop distance in R (how wide is the stop?)
- Pullback depth (how far from MA high to entry?)

### Target variable
Binary: did the trade reach `target_r >= 3.0` within 90 days? (1 = yes, 0 = no/stopped out)

Could also use continuous: final R-multiple achieved.

### Why this is valuable
1. **Validates our filters**: confirms RSI 40-50 is genuinely predictive, not curve-fit noise
2. **Discovers new signals**: features we haven't considered may have high importance
3. **Explains the 2022 failure**: which features were "wrong" on 2022 losing trades?
4. **Informs focusgrid design**: axis choices based on feature importance, not intuition
5. **Low overfitting risk**: this is analysis on existing trades, not a new signal generator

### The challenge: sample size
- pullback_v3 generates ~55 trades/year in a good year
- 3 years of IS data = ~150-200 trades
- Random Forest wants thousands of samples for reliable feature importances
- **Mitigation**: use permutation importance + confidence intervals; treat findings as
  directional signals rather than definitive conclusions; validate on OOS trades

### Process
1. Run backtest on IS data (2021-2023), collect all trades with full entry context
2. Compute features for each trade at entry date
3. Train Random Forest (or XGBoost) with cross-validation
4. Extract feature importances + SHAP values for interpretability
5. Compare to our current filter choices — does the model agree?
6. Run on OOS trades (2024) to check if importances hold

### Implementation notes
- Requires adding feature logging to the backtest engine (capture indicator values at entry)
- Or: reconstruct features from trades CSV + raw price data (simpler, no engine changes)
- Libraries: `scikit-learn` (RandomForestClassifier), `shap` (SHAP values)
- Output: feature importance chart, SHAP summary plot, list of top predictors

### Complexity: **Moderate**
Main work is feature engineering (computing all candidate features for each trade entry
from raw OHLCV data). The ML part itself is straightforward. Needs careful handling of
time-series cross-validation to avoid lookahead.

---

## Level 3: ML Signal Generation

### What it is
Replace rule-based entry conditions with a trained ML model that scores each setup daily.

### Why not now
- Financial time series are non-stationary — models trained on 2021-2023 have no
  knowledge of regime shifts
- Sample sizes are tiny (55 trades/year) — ML needs far more
- Overfitting is much harder to detect than with rule-based systems
- Loses interpretability — can't reason about why a trade was taken
- Requires full MLOps infrastructure (feature stores, retraining pipelines, drift detection)

**Verdict: premature at Stage 1. Revisit at Stage 3 with live data accumulation.**

---

## Guiding Principles (decided 2026-03-04)

1. **ML is an add-on, not a replacement.** Grid sweep, focusgrid, and promotion mechanisms
   are the core pipeline and stay intact. ML adds diagnostic and optimization layers on top.

2. **No rabbit holes.** Each ML addition must be self-contained — a script that reads
   existing outputs (trades CSV, raw OHLCV) and produces a report. No engine changes,
   no new infrastructure dependencies for Stage 1.

3. **Full ML enablement is Stage 3-4.** Once live trade data accumulates (2+ years),
   the sample size and non-stationarity problems become tractable. Not before.

4. **Bayesian is optimization infrastructure, not ML.** It belongs in the same toolbox
   as the grid runner. Build it when onboarding the next strategy (natural trigger),
   not as a standalone ML initiative.

---

## Recommended Sequencing (updated)

```
Stage 1 (now)
├── Bayesian runner (cli/bayes_runner.py)
│     → build when onboarding second strategy
│     → flatgrid + Bayesian in parallel, cross-interpret
│     → Priority: P2 (not urgent until next strategy)
│
└── Feature importance script (cli/analyze_features.py)
      → post-hoc analysis on trades CSV + raw OHLCV
      → no engine changes, read-only
      → Priority: P2 (after paper trading infrastructure)

Stage 3-4
└── Full ML enablement
      → RF surrogate + multi-window optimization
      → ML signal generation
      → Requires 2+ years live data
```

---

## Open Questions

1. **Feature logging**: Should the backtest engine emit a feature snapshot at each entry,
   or reconstruct from raw data post-hoc? Engine changes are cleaner but intrusive.
2. **Sample pooling**: Can we pool trades across multiple strategies/periods to get enough
   samples for Level 2? Or does each strategy need its own model?
3. **Optuna objective**: single metric (expectancy_r) or multi-objective
   (expectancy_r + DD + trade count)? Optuna supports Pareto-front multi-objective.

---

## Related Docs
- `design/13-config-and-experiment-architecture.md` — grid sweep architecture
- `design/08-market-regime-filter.md` — regime as context feature for Level 2
- `design/14-risk-ladder.md` — risk state as context feature for Level 2
