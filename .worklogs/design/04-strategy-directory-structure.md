# Strategy Directory Structure — Cohesion vs Convention

**Created:** 2026-03-02
**Status:** Design decision — Hybrid approach (strategy subdirectories)
**Context:** Should strategies be scattered across 3 directories (src/, config/, tests/) following Python convention, or organized as self-contained modules with all components in one place?

---

## The Question

**Current structure (Python convention):**
```
src/serenity/strategy/
  ├── base.py
  ├── registry.py
  ├── pullback.py
  └── breakout.py

config/strategies/
  ├── pullback.yaml
  ├── pullback_aggressive.yaml
  └── breakout.yaml

tests/strategy/
  ├── test_pullback.py
  └── test_breakout.py
```

**Proposed structure (strategy-centric cohesion):**
```
strategies/                          # At project root
  ├── pullback/
  │   ├── __README__.md              # Draft (hypothesis in plain English)
  │   ├── pullback.py                # Implementation
  │   ├── pullback.yaml              # Base config
  │   ├── pullback_aggressive.yaml   # Variation 1
  │   ├── pullback_conservative.yaml # Variation 2
  │   └── test_pullback.py           # Tests
  └── breakout/
      ├── __README__.md
      ├── breakout.py
      ├── breakout.yaml
      └── test_breakout.py
```

**Key insight:** Strategies are **first-class entities** in a trading system. Each strategy is a self-contained module (concept + code + config + tests). Why scatter them across 3 directories?

---

## Pros of Strategy-Centric Cohesion

### 1. Everything in One Place

```bash
# Want to understand pullback strategy?
$ ls strategies/pullback/
__README__.md                    # Hypothesis (plain English)
pullback.py                  # Implementation
pullback.yaml                # Base parameters
pullback_aggressive.yaml     # Variation 1
pullback_conservative.yaml   # Variation 2
test_pullback.py             # Tests
```

**One directory, complete picture.** No jumping between `src/`, `config/`, `tests/`.

### 2. README as Draft (Tier 0)

```markdown
# strategies/pullback/__README__.md

## Hypothesis
Buy pullbacks to the 20 MA in established uptrends when RSI shows strength.

## Entry Conditions
1. Price > 50 MA (uptrend confirmed)
2. Price touched 20 MA (pullback occurred)
3. RSI 40-60 (momentum not overbought)

## Stop: 1.5 ATR below entry
## Target: 2.5R

## Variations
- **Aggressive:** RSI 30-70, 2.0R target, tighter MA (15)
- **Conservative:** RSI 45-55, 2.0R target, wider MA (30)
```

**This IS the draft** (before any code is written). Forces articulation of hypothesis in plain English.

Ties to D-015 (Three Tiers):
- **Tier 0 (Draft):** __README__.md — concept only
- **Tier 1 (Develop):** pullback.py — code implementing concept
- **Tier 2 (Tune):** pullback_aggressive.yaml — parameter variations

### 3. Git History is Meaningful

```bash
$ git log strategies/pullback/
# Shows: concept evolution, code changes, config tweaks, test updates
# All in one coherent narrative
```

vs current (scattered):
```bash
$ git log src/serenity/strategy/pullback.py config/strategies/pullback.yaml tests/strategy/test_pullback.py
# Three separate files, hard to see full story
```

### 4. Shareability — Distribute Strategies Easily

```bash
# Share a strategy with a colleague or archive for reference:
$ tar -czf pullback_strategy.tar.gz strategies/pullback/

# They unpack and have: concept, code, config, tests
# Self-contained module
```

vs current: "Here's the .py file, and the config is in `config/strategies/`, and tests are in `tests/strategy/`..."

### 5. Mental Model Alignment

**How you think:** "I'm working on the pullback strategy"
**What you do:** `cd strategies/pullback/`

vs current:
**How you think:** "I'm working on the pullback strategy"
**What you do:** Open 3 files in 3 directories

**Cognitive load reduced** — directory structure matches mental model.

### 6. Config Variations Co-Located

```
pullback/
  ├── config.yaml              # Base (RSI 40-60, target 2.5R)
  ├── config_aggressive.yaml   # Variation 1 (RSI 30-70, target 3.0R)
  └── config_conservative.yaml # Variation 2 (RSI 45-55, target 2.0R)
```

**Immediately clear** these are all versions of the same strategy. Easy to compare parameter differences.

---

## Cons of Strategy-Centric Cohesion

### 1. Breaks Python Package Structure

Python expects:
```
src/package_name/
  module1.py
  module2.py
```

Proposed structure:
```
strategies/           # Not under src/
  pullback/
    pullback.py       # How do you import this?
```

**Import path becomes awkward:**
```python
# Would need to add strategies/ to PYTHONPATH
from strategies.pullback.pullback import Pullback  # Redundant

# vs current (clean):
from serenity.strategy.pullback import Pullback
```

### 2. Test Discovery

pytest expects:
```
tests/
  test_*.py
```

Proposed:
```
strategies/pullback/test_pullback.py
```

pytest won't discover by default. Need custom config:
```ini
# pytest.ini
[pytest]
testpaths = strategies/*/test_*.py
```

Not a dealbreaker, but unconventional.

### 3. Config Loading Complexity

Current loader:
```python
config_dir / "strategies" / "*.yaml"  # Simple glob
```

Proposed:
```python
strategies_dir / "*" / "*.yaml"  # Scan subdirs, filter out __README__.md, etc.
```

More complex, but manageable.

### 4. IDE/Tooling Confusion

Most Python IDEs expect:
- `src/` for source code
- `tests/` for tests
- Import completion based on `src/` in PYTHONPATH

Proposed structure might confuse:
- Auto-imports
- Linting (ruff, mypy)
- Type checking
- Code navigation

### 5. Mixed File Types in Same Directory

`.py`, `.yaml`, `.md` in same directory. Some argue this violates "separation of concerns."

**Counter-argument:** Cohesion > separation for self-contained modules. Microservices do this (each service dir has code, config, docs).

---

## Hybrid Approach (Recommended)

Keep Python package structure **but** organize strategies as self-contained subdirectories:

```
src/serenity/
  ├── core/
  ├── data/
  ├── risk/
  ├── backtest/
  └── strategies/                     # Note: plural, strategy-centric
      ├── __init__.py
      ├── base.py                     # Shared base class
      ├── registry.py                 # Shared registry
      ├── pullback/
      │   ├── __init__.py             # Exports: from .strategy import Pullback
      │   ├── __README__.md               # Draft (hypothesis, params, rules)
      │   ├── strategy.py             # Implementation
      │   ├── config.yaml             # Base config
      │   ├── config_aggressive.yaml  # Variation 1
      │   └── config_conservative.yaml # Variation 2
      └── breakout/
          ├── __init__.py
          ├── __README__.md
          ├── strategy.py
          ├── config.yaml
          └── config_conservative.yaml

tests/strategies/                     # Mirror structure
  ├── pullback/
  │   └── test_strategy.py
  └── breakout/
      └── test_strategy.py
```

**Alternative (full co-location):** Put tests in strategy subdirectories:
```
src/serenity/strategies/pullback/
  ├── strategy.py
  ├── test_strategy.py              # Co-located
  └── ...
```

Then configure pytest:
```toml
# pyproject.toml
[tool.pytest.ini_options]
testpaths = ["src/serenity/strategies"]
python_files = ["test_*.py"]
```

This works but is unconventional for Python projects. Most keep `tests/` separate.

---

## Comparison Table

| Dimension | Current (Scattered) | Proposed (Root-level) | Hybrid (Subdirs) |
|-----------|---------------------|----------------------|------------------|
| **Cohesion** | ❌ Low (3 directories) | ✅ High (1 directory) | ✅ High (1 subdir) |
| **Python conventions** | ✅ Standard | ❌ Non-standard | ✅ Standard |
| **Import paths** | ✅ Clean | ❌ Awkward | ✅ Clean |
| **Git history** | ❌ Scattered | ✅ Cohesive | ✅ Cohesive |
| **README as draft** | ❌ No natural place | ✅ Natural | ✅ Natural |
| **Config co-location** | ❌ Separate dir | ✅ Same dir | ✅ Same dir |
| **IDE support** | ✅ Full | ⚠️ May confuse | ✅ Full |
| **Test discovery** | ✅ Standard | ⚠️ Custom config | ✅ Standard (if tests/ separate) |
| **Shareability** | ❌ Hard (3 files) | ✅ Easy (tar one dir) | ✅ Easy (tar one subdir) |
| **Config loading** | ✅ Simple | ⚠️ Scan subdirs | ⚠️ Scan subdirs |

**Winner:** Hybrid (strategy subdirectories under `src/serenity/strategies/`)

---

## Implementation: Hybrid Approach

### Directory Structure

```
src/serenity/strategies/
  ├── __init__.py                    # Empty or exports common utilities
  ├── base.py                        # Strategy base class (from old strategy/)
  ├── registry.py                    # Strategy registry (from old strategy/)
  ├── pullback/
  │   ├── __init__.py                # from .strategy import Pullback
  │   ├── __README__.md                  # Draft, hypothesis, params
  │   ├── strategy.py                # Implementation (or pullback.py)
  │   ├── config.yaml                # Base config
  │   ├── config_aggressive.yaml
  │   └── config_conservative.yaml
  └── archive/                       # Archived strategies (existing)
      ├── swing_trend.py
      ├── breakout.py
      └── mean_reversion.py

tests/strategies/
  ├── pullback/
  │   └── test_strategy.py
  └── breakout/
      └── test_strategy.py
```

### Import Paths

**Before:**
```python
from serenity.strategy.pullback import Pullback
from serenity.strategy.base import Strategy
```

**After:**
```python
from serenity.strategies.pullback import Pullback
from serenity.strategies.base import Strategy
```

**Implementation in `__init__.py`:**
```python
# src/serenity/strategies/pullback/__init__.py
from .strategy import Pullback

__all__ = ['Pullback']
```

### Config Loader Update

**Before:**
```python
# config/loader.py
strategies_dir = config_dir / "strategies"
for yaml_file in strategies_dir.glob("*.yaml"):
    config = load_yaml(yaml_file)
    strategies[config['name']] = config
```

**After:**
```python
# config/loader.py
strategies_src_dir = Path("src/serenity/strategies")

for strategy_dir in strategies_src_dir.iterdir():
    if not strategy_dir.is_dir():
        continue
    if strategy_dir.name in ['__pycache__', 'archive']:
        continue

    # Load all config*.yaml files in this strategy directory
    for config_file in strategy_dir.glob("config*.yaml"):
        config = load_yaml(config_file)
        strategies[config['name']] = config
```

**Result:** Configs now loaded from `src/serenity/strategies/*/config*.yaml`

### __README__.md Template

```markdown
# Strategy: [Name]

**Created:** YYYY-MM-DD
**Status:** Draft | Development | Lab | Paper | Live

---

## Hypothesis

[One paragraph: What edge are you exploiting? Why does it work?]

---

## Entry Conditions

1. [Condition 1 — e.g., Price > 50 MA]
2. [Condition 2 — e.g., Price touched 20 MA]
3. [Condition 3 — e.g., RSI 40-60]
4. [Optional: Condition 4]

---

## Exit Rules

**Stop Loss:** [Method — e.g., 1.5 ATR below entry]

**Target:** [Method — e.g., 2.5R above entry]

**Trailing:** [Optional — e.g., Trail by 1 ATR after 1.5R profit]

---

## Expected Metrics

| Metric | Target |
|--------|--------|
| Holding period | 5-15 days |
| Win rate | 40-50% |
| Expectancy | >0.3R |
| Profit factor | >1.5 |

---

## Parameters

| Parameter | Base | Aggressive | Conservative |
|-----------|------|------------|--------------|
| trend_ma  | 50   | 40         | 100          |
| entry_ma  | 20   | 15         | 30           |
| rsi_range | 40-60| 30-70      | 45-55        |
| atr_multiple | 1.5 | 1.2      | 2.0          |
| target_r  | 2.5  | 3.0        | 2.0          |

---

## Variations

### Base
[Default configuration for balanced risk/reward]

### Aggressive
[Higher R target, wider RSI range, shorter MA periods]
**Use when:** High conviction, strong trends

### Conservative
[Lower R target, tighter RSI range, longer MA periods]
**Use when:** Uncertain markets, lower conviction

---

## Iteration Log

### 2026-03-05: Initial draft
- Hypothesis defined
- Parameters chosen based on [rationale]

### 2026-03-10: Backtest results (Lab)
- 5-year backtest: 0.4R expectancy, 45% win rate, 12-day avg hold
- Walk-forward: OOS performance at 65% of IS (acceptable)
- Sensitivity: Robust to ±20% parameter changes

### 2026-03-15: Parameter adjustment
- Increased ATR multiple from 1.2 → 1.5 (stops too tight)
- Re-ran backtest: expectancy improved to 0.5R

[Continue logging all major changes]
```

This template becomes the **living document** for each strategy. Updated as the strategy evolves through Draft → Lab → Paper → Live.

---

## Migration Plan

### Phase 1: Restructure Package

```bash
# 1. Create new structure
mkdir -p src/serenity/strategies/pullback
mkdir -p tests/strategies/pullback

# 2. Move shared files
mv src/serenity/strategy/base.py src/serenity/strategies/
mv src/serenity/strategy/registry.py src/serenity/strategies/

# 3. For each strategy (when creating new ones):
#    - Create subdirectory under strategies/
#    - Create __README__.md (draft)
#    - Implement strategy.py
#    - Create config.yaml variants
#    - Create tests/strategies/[name]/test_strategy.py
```

### Phase 2: Update Imports

```python
# Find and replace across codebase
# Old: from serenity.strategy import
# New: from serenity.strategies import
```

### Phase 3: Update Config Loader

Update `config/loader.py` to scan `src/serenity/strategies/*/config*.yaml`

### Phase 4: Update Tests

Move tests to mirror new structure: `tests/strategies/[name]/test_strategy.py`

---

## When to Push Back (Cons That Matter)

**Push back on cohesive structure IF:**

**1. Building a pip-installable library**
- If `pip install serenity-trading` is the goal
- Then Python conventions are mandatory (scattered structure)
- BUT: This is a **personal trading system**, not a library

**2. Large team (10+ developers)**
- Python conventions reduce onboarding friction
- Familiarity > cohesion for large teams
- BUT: Stage 1 = 1-2 person team

**3. Strategies are tiny (50 LOC)**
- Overhead of subdirectories not worth it for tiny files
- BUT: Swing/positional strategies = 200-300 LOC + configs + tests (substantial)

**None of these apply to Stage 1.** Solo developer, personal system, complex strategies.

---

## Decision

**Use hybrid approach:**
- Strategy subdirectories under `src/serenity/strategies/`
- Each strategy has: __README__.md (draft), strategy.py (code), config*.yaml (variants)
- Tests mirror structure in `tests/strategies/`
- Configs loaded from strategy subdirectories (not separate config/ dir)

**Benefits:**
✅ Cohesion (all strategy components in one place)
✅ Clean imports (valid Python package)
✅ README as draft (Tier 0 before coding)
✅ Config co-location (variations next to code)
✅ Meaningful git history (full strategy evolution in one log)
✅ IDE support (standard Python structure)

**Trade-offs:**
⚠️ Config loader slightly more complex (scan subdirs)
⚠️ Small refactor needed (move files, update imports)

**Implementation priority:** Next strategy onboarding (apply to new strategies first, migrate old ones if needed)

---

## Related Decisions

- D-015: Three tiers of strategy changes (Tier 0 = draft in __README__.md)
- D-027: Strategy directory structure (see decisions log)
