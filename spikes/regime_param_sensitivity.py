"""Regime-aware parameter sensitivity via Random Forest feature importance.

Spike only — not part of the production pipeline.
scikit-learn is a spike-only dependency.

Usage:
    PYTHONPATH=src .venv/bin/python spikes/regime_param_sensitivity.py

Reads the four regime-sliced grid sweep CSVs, builds a results matrix
(144 combos × 4 regime windows), fits a RandomForestRegressor on each
target (per-regime expectancy and cross-regime average), and prints a
ranked feature importance table.

Input CSVs (edit paths if run dirs differ):
    BT-1: 2021-2023  bear + recovery
    BT-2: 2022-2024  recovery + bull
    BT-3: 2023-2024  pure bull
    BT-4: 2021-2024  full period baseline
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestRegressor

# ---------------------------------------------------------------------------
# Config — update run dirs if needed
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent

SWEEPS = {
    "bt1_bear_recovery":  ROOT / "output/grid/pullback_flatgrid/20260304_202419/summary.csv",
    "bt2_recovery_bull":  ROOT / "output/grid/pullback_flatgrid/20260304_220112/summary.csv",
    "bt3_pure_bull":      ROOT / "output/grid/pullback_flatgrid/20260305_012233/summary.csv",
    "bt4_full_period":    ROOT / "output/grid/pullback_flatgrid/20260305_033947/summary.csv",
}

PARAM_COLS = [
    "ma_period",
    "use_adx_filter",
    "use_rsi_filter",
    "use_dual_ma",
    "method",
    "primary_target_r",
]

RF_PARAMS = dict(n_estimators=300, random_state=42, n_jobs=-1)

# ---------------------------------------------------------------------------
# Load and merge
# ---------------------------------------------------------------------------

def load_matrix() -> pd.DataFrame:
    dfs = {}
    for label, path in SWEEPS.items():
        df = pd.read_csv(path)
        df = df.set_index("combo_id")[PARAM_COLS + ["expectancy_r"]]
        df = df.rename(columns={"expectancy_r": f"er_{label}"})
        dfs[label] = df

    matrix = list(dfs.values())[0][PARAM_COLS].copy()
    for label, df in dfs.items():
        matrix[f"er_{label}"] = df[f"er_{label}"]

    # Encode categoricals
    matrix["method"] = matrix["method"].map({"pullback_low": 0, "atr_multiple": 1})
    matrix["use_adx_filter"] = matrix["use_adx_filter"].astype(int)
    matrix["use_rsi_filter"] = matrix["use_rsi_filter"].astype(int)
    matrix["use_dual_ma"] = matrix["use_dual_ma"].astype(int)

    return matrix

# ---------------------------------------------------------------------------
# RF importance
# ---------------------------------------------------------------------------

def fit_importance(X: pd.DataFrame, y: pd.Series, label: str) -> pd.Series:
    rf = RandomForestRegressor(**RF_PARAMS)
    rf.fit(X, y)
    return pd.Series(rf.feature_importances_, index=X.columns, name=label)


def run() -> None:
    print("=" * 60)
    print("REGIME-AWARE PARAMETER SENSITIVITY — RF FEATURE IMPORTANCE")
    print("=" * 60)

    matrix = load_matrix()
    print(f"\nMatrix: {len(matrix)} combos × {len(SWEEPS)} regime windows\n")

    X = matrix[PARAM_COLS]
    er_cols = [c for c in matrix.columns if c.startswith("er_")]

    # Add cross-regime targets
    matrix["er_mean"]     = matrix[er_cols].mean(axis=1)
    matrix["er_min"]      = matrix[er_cols].min(axis=1)   # worst-case regime
    matrix["er_positive"] = (matrix[er_cols] > 0).all(axis=1).astype(int)

    targets = er_cols + ["er_mean", "er_min"]

    # Fit RF for each target
    importances = {}
    for target in targets:
        importances[target] = fit_importance(X, matrix[target], target)

    imp_df = pd.DataFrame(importances)

    # Summary: mean importance across all regime targets
    imp_df["mean_across_regimes"] = imp_df[er_cols].mean(axis=1)
    imp_df = imp_df.sort_values("mean_across_regimes", ascending=False)

    # ---------------------------------------------------------------------------
    # Print results
    # ---------------------------------------------------------------------------

    print("FEATURE IMPORTANCE (sorted by mean cross-regime importance)")
    print("-" * 60)
    header = f"{'Parameter':<22}" + "".join(f"{'bt'+str(i+1):>8}" for i in range(4))
    header += f"{'mean':>8}  {'er_mean':>8}  {'er_min':>8}"
    print(header)
    print("-" * 60)

    for param, row in imp_df.iterrows():
        bt_vals = "".join(f"{row[c]:>8.3f}" for c in er_cols)
        print(
            f"{param:<22}{bt_vals}"
            f"{row['mean_across_regimes']:>8.3f}  "
            f"{row['er_mean']:>8.3f}  "
            f"{row['er_min']:>8.3f}"
        )

    print("\n")
    print("REGIME EXPECTANCY SUMMARY (per window)")
    print("-" * 60)
    for col in er_cols:
        vals = matrix[col]
        pct_pos = (vals > 0).mean() * 100
        print(f"  {col:<28}  mean={vals.mean():+.3f}R  "
              f"median={vals.median():+.3f}R  "
              f"positive={pct_pos:.0f}%")

    print("\n")
    print("COMBOS POSITIVE ACROSS ALL REGIMES")
    print("-" * 60)
    robust = matrix[matrix["er_positive"] == 1].copy()
    robust = robust.sort_values("er_mean", ascending=False)
    print(f"  {len(robust)}/{len(matrix)} combos positive in all 4 windows\n")
    if len(robust) > 0:
        # Decode back for readability
        display = robust[PARAM_COLS + er_cols + ["er_mean"]].copy()
        display["method"] = display["method"].map({0: "pullback_low", 1: "atr_multiple"})
        print(display.head(10).to_string(index=True))

    print("\n")
    print("INTERPRETATION NOTES")
    print("-" * 60)
    print("  high importance = parameter explains variance in expectancy across combos")
    print("  importance rank ≠ direction (doesn't say whether to increase or decrease)")
    print("  importance ≠ causation — validate hypotheses via walk-forward OOS")
    print("  er_min importance = which params matter most in the worst-case regime")


if __name__ == "__main__":
    run()
