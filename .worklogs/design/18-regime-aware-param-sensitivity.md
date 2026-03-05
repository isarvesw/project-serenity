# Regime-Aware Parameter Sensitivity (RF Feature Importance)

**Status:** SPIKE — research only, not part of production pipeline
**Depends on:** Regime-sliced grid sweeps (BT-1 through BT-4)

---

## Problem

Grid sweeps optimize parameters against a single time window. A parameter combination
that scores well on 2021–2024 may be regime-tuned — performing well because that window
happened to contain a favourable regime, not because the parameter is structurally sound.

There is currently no systematic way to distinguish:
- **Robust parameters** — work across bear, recovery, and bull regimes
- **Regime-tuned parameters** — work only in one regime; likely to fail when regime shifts

---

## Proposed Approach

### Step 1: Regime-sliced grid sweeps

Run the existing grid (pullback_flatgrid or focusgrid) against each regime window:

| Window | Period | Regime character |
|---|---|---|
| BT-1 | 2021–2023 | Bear + recovery |
| BT-2 | 2022–2024 | Recovery + bull |
| BT-3 | 2023–2024 | Pure bull |
| BT-4 | 2021–2024 | Full period baseline |

Each sweep produces a `summary.csv` with one row per parameter combination.

### Step 2: Build results matrix

Merge the four summary CSVs on `combo_id` (parameter values). Result:

```
combo_id | ma_period | use_rsi | atr_mult | ... | E(R)_bt1 | E(R)_bt2 | E(R)_bt3 | E(R)_bt4
```

Each row = one parameter combination, columns = expectancy per regime window.

### Step 3: RF feature importance

```python
from sklearn.ensemble import RandomForestRegressor
import pandas as pd

# Target: average expectancy across all regime windows (or worst-case)
results['target'] = results[['E(R)_bt1', 'E(R)_bt2', 'E(R)_bt3', 'E(R)_bt4']].mean(axis=1)

X = results[param_columns]   # ma_period, use_rsi_filter, atr_mult, ...
y = results['target']

rf = RandomForestRegressor(n_estimators=200, random_state=42)
rf.fit(X, y)

importances = pd.Series(rf.feature_importances_, index=param_columns).sort_values(ascending=False)
```

RF captures parameter interactions that simple groupby aggregations miss — e.g.
`use_rsi=true` may only help when `ma_period > 80`.

### Step 4: Interpretation

- **High importance across all regime targets** → parameter is doing structural work
- **High importance only for bull-regime target** → regime-tuned, treat with caution
- **Low importance everywhere** → parameter is noise; consider fixing it or removing it
  from the grid to reduce search space

---

## What This Is NOT

- Not a production optimization system
- Not a replacement for walk-forward validation
- Not a way to mechanically select parameters for the next model

The output is **a ranked list of "these params seem to matter most across regimes"** —
qualitative input for m004 design decisions, not a mechanical selection rule.

---

## Implementation Notes

- Implement as a **plain Python script** (`spikes/regime_param_sensitivity.py`) — not a
  Jupyter notebook, not a CLI tool. A script is simpler, cleaner to version control, and
  sufficient for this task — the output is a ranked list, not an interactive exploration.
- Run it directly: `PYTHONPATH=src .venv/bin/python spikes/regime_param_sensitivity.py`
- `scikit-learn` as a spike-only dependency — do NOT add to `pyproject.toml` main deps;
  install manually in the venv when running the spike: `uv pip install scikit-learn`
- Script should be self-contained: reads the 4 summary CSVs, merges, fits RF, prints
  importances, optionally saves a bar chart. Done.
- If results are useful, document findings in a follow-up spike doc before acting on them.
- Convert to a notebook only if interactive exploration becomes necessary — don't start there.

---

## Boundary

This spike informs **model design** (which parameters to prioritise in m004). It does
not inform **deployment** decisions. Walk-forward OOS validation remains the gate for
promoting any new model.

---

## Trigger

Run after:
1. Rolling window WF results are reviewed (current background runs)
2. Regime-sliced grid sweeps (BT-1 through BT-4) are run

**See also:** `design/15-ml-optimization-and-analysis.md` for broader ML research context
