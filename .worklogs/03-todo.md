# Serenity Todo List

Backlog of pending tasks, ordered by priority within each group.

**Priority levels:**
- `P1` — Current focus / blocking progress
- `P2` — Next up, well-defined
- `P3` — Backlog, not yet scoped

---

## P1 — Current Focus

- [ ] **Paper trading infrastructure**
  Setup paper trading environment (Zone: Paper). Broker integration or simulated
  live feed. Prerequisite for moving pullback_v3 out of Lab Zone.

---

## P2 — Next Up

- [ ] **Bayesian runner** (`cli/bayes_runner.py`)
  Optuna-based parameter optimizer as parallel track to flatgrid. Run flatgrid +
  Bayesian in parallel, cross-interpret results before promoting a winner.
  Trigger: onboarding the next strategy.
  Ref: `design/15-ml-optimization-and-analysis.md` (Level 1), D-041, D-042.

- [ ] **Feature importance script** (`cli/analyze_features.py`)
  Post-hoc Random Forest analysis on trades CSV + raw OHLCV. Reconstructs entry
  features (RSI value, MA distance, ATR percentile, regime state, VIX, etc.),
  trains RF, outputs feature importance chart + SHAP summary. Read-only, no engine
  changes. Run after paper trading phase when more trade data exists.
  Ref: `design/15-ml-optimization-and-analysis.md` (Level 2), D-042.

- [ ] **Model registry** (`config/registry/models.yaml`)
  Registry mapping model IDs (m001, m002…) to human descriptions, promotion date,
  IS window, key params, and OOS validation results. Rename pullback_v1/v2/v3
  config files to m001/m002/m003.
  Ref: D-040.

- [ ] **Extended walk-forward on pullback_v4 candidate**
  `ma=115, no-rsi, atr_multiple, target=2.5` (Sharpe=0.597, T=265 from focusgrid).
  Run full WF + 2024/2025 OOS before deciding whether to promote as m002.
  Ref: `checkpoints/2026-03-04-1545.md`.

---

## P3 — Backlog

- [ ] **Fix pre-existing test failures**
  `tests/data/test_yfinance_provider.py` and `tests/universe/test_builder.py`
  have known failures (2 skipped tests in universe builder). Low urgency but
  should be clean before Paper Zone.

- [ ] **Demote risk-rejection logs from WARNING to INFO**
  During grid sweeps, 100k+ WARNING messages ("Risk REJECTED") cause I/O overhead
  and flood logs. Demote to INFO or add a throttle/counter.

- [ ] **Annual re-optimization protocol**
  Document the process: re-run flatgrid + Bayesian on rolling 3-year IS window
  each year. Decide: same params = confidence up, new params = regime shift,
  investigate before updating.

- [ ] **Stage 3-4: Full ML enablement**
  RF surrogate models, multi-window optimization, ML signal generation.
  Prerequisite: 2+ years of live trade data.
  Ref: D-042, `design/15-ml-optimization-and-analysis.md` (Level 3).

---

## Completed

- [x] pullback_v3 grid sweep (flatgrid 144 combos + focusgrid 24 combos)
- [x] pullback_v3 promoted (E(R)=+0.462R, IS 2021-2023)
- [x] Walk-forward validation (2020-2023, 6 windows)
- [x] Walk-forward extended (2021-2025, 8 windows, avg OOS E(R)=+0.457R)
- [x] 2024 OOS backtest (E(R)=+2.59R, +56.7%, Sharpe=1.69)
- [x] 2025 OOS backtest (E(R)=+0.11R, +5.8%, Sharpe=0.12)
- [x] Vocabulary decisions: Zone/Stage/Model (D-040)
- [x] ML scope defined for Stage 1 (D-041, D-042, design/15)
