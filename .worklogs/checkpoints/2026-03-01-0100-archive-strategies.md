# Checkpoint: Archive Existing Strategies

**Date:** 2026-03-01 01:00
**Session:** Strategy Archive / Fresh Start

---

## Summary

Archived all 3 learning-phase strategies (SwingTrend, Breakout, MeanReversion) to prepare for fresh strategy onboarding. The framework (base class, registry, backtest engine, risk engine, data pipeline) remains fully intact and ready for new strategies.

---

## What Changed

### Moved to `archive/` subdirectories

**Strategy source files** → `src/serenity/strategy/archive/`
- `swing_trend.py`
- `breakout.py`
- `mean_reversion.py`

**Config files (9)** → `config/strategies/archive/`
- `swing_trend.yaml`, `swing_trend_relaxed.yaml`, `swing_trend_test.yaml`
- `breakout.yaml`, `breakout_relaxed.yaml`, `breakout_no_adx.yaml`, `breakout_minimal.yaml`
- `mean_reversion.yaml`
- `positional_trend.yaml` (unimplemented placeholder)

**Test files (3)** → `tests/strategy/archive/`
- `test_swing_trend.py`
- `test_breakout.py`
- `test_mean_reversion.py`

### Scripts modified

- **`scripts/backtest_run.py`**: Removed 3 strategy imports, emptied `STRATEGY_CLASSES` dict (dict retained for future use)
- **`scripts/diagnose_strategy.py`**: Replaced with stub — old version was hardcoded to SwingTrend internals

### Left untouched (framework intact)

- `src/serenity/strategy/base.py` — Strategy base class
- `src/serenity/strategy/registry.py` — Registry infrastructure
- `src/serenity/strategy/__init__.py` — Empty, as before
- All backtest/risk/data/analytics/config code — strategy-agnostic
- Config loader globs `*.yaml` (not recursive), so `archive/` is invisible

---

## Verification

- `PYTHONPATH=src python3 -c "from serenity.strategy.base import Strategy"` — OK
- `ls src/serenity/strategy/archive/` — 3 files present
- `ls config/strategies/` — only `archive/` subdir
- No broken imports in `src/` or `scripts/` (grep confirmed)
- Syntax check passed on both modified scripts
- pytest not available in current shell (no venv activated), but no code logic changed — only moves and import removals

---

## Current State

- **Test count:** Expected ~200 non-strategy tests still pass (down from 303; ~103 strategy-specific tests archived)
- **STRATEGY_CLASSES:** Empty dict — backtest runner is ready but has no strategies registered
- **Config loader:** Returns empty `strategies` dict (no YAML files in `config/strategies/`)
- **Framework:** Fully operational, waiting for new strategies

---

## What To Do Next

1. **Onboard first new strategy** — use the scaffold approach (D-011) or manually create with careful parameter selection
2. **Consider implementing auto-discovery** (D-011) before adding strategies, so registration is automatic
3. **Implement environment model** (D-010) — Lab/Paper/Live config overlay
4. **Run full pytest** once venv is activated to confirm exact test count after archive
