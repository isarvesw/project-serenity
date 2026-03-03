# Module Organization: Strategies vs Infrastructure

**Created:** 2026-03-02
**Status:** Design decision — Two-tier approach
**Context:** Should the self-contained subdirectory approach used for strategies be extended to all modules (risk, backtest, data, etc.)?

---

## The Question

After deciding to organize strategies as self-contained subdirectories with co-located README + code + configs (D-027), should we extend this pattern to infrastructure modules?

**Proposed extension:**
```
src/serenity/risk/
  ├── __README__.md
  ├── engine.py
  ├── sizing.py
  ├── heat.py
  ├── config.yaml              # Co-locate global config
  └── test_*.py                # Co-locate tests

src/serenity/backtest/
  ├── __README__.md
  ├── engine.py
  ├── fills.py
  ├── config.yaml
  └── test_*.py
```

**User's reasoning:** "Mental mapping" — having all components of a module in one place

**Question:** Is mental mapping good enough reasoning to extend this pattern?

---

## Key Insight: Strategies ≠ Infrastructure

### Strategies are First-Class Entities That Multiply

```
You'll have:        Mental model:
- pullback          "I'm working on the pullback strategy"
- breakout          "I'm working on breakout strategy"
- mean_reversion    "I'm adding mean reversion"
- ...5-10+ strategies

Each is:
✅ Independent (can develop/test/deploy separately)
✅ Has own lifecycle (draft → lab → paper → live)
✅ Can be turned on/off without affecting others
✅ Self-contained logic + config + tests
```

**Cohesion benefit:** **HIGH** — organization matters when you have 10+ discrete units

---

### Infrastructure Modules are Singleton System Components

```
You'll have:        Mental model:
- ONE risk engine   "The risk engine needs fixing"
- ONE backtest engine "The backtest engine..."
- ONE data pipeline   "The data pipeline..."

Each is:
❌ Tightly coupled (backtest calls risk, risk calls data)
❌ Shared lifecycle (all part of same system)
❌ Can't be deployed independently
❌ Singleton (you won't have 10 risk engines)
```

**Cohesion benefit:** **LOW** — doesn't multiply, so organization less critical

---

## Analysis: What Would "Self-Contained Infrastructure" Look Like?

### Example: Risk Engine

**Proposed structure:**
```
src/serenity/risk/
  ├── __README__.md              # Module documentation
  ├── engine.py
  ├── sizing.py
  ├── heat.py
  ├── clustering.py
  ├── config.yaml            # Risk limits co-located
  └── test_*.py              # Tests co-located
```

**Current structure:**
```
src/serenity/risk/
  ├── engine.py
  ├── sizing.py
  ├── heat.py
  └── clustering.py

config/risk.yaml             # Global config (separate)
tests/risk/test_*.py         # Tests (separate)
```

**Difference:** Co-locate config and tests

---

## Problems with Co-Location for Infrastructure

### 1. Config Semantics Are Different

**Strategy configs are instance-specific:**
```
strategies/pullback/config.yaml            # Pullback-specific params
strategies/pullback/config_aggressive.yaml # Variation 1
strategies/breakout/config.yaml            # Breakout-specific params
```

Each strategy has its own config. Co-location makes sense.

**Infrastructure configs are global:**
```
config/risk.yaml        # System-wide risk limits (applies to ALL strategies)
config/backtest.yaml    # Backtest settings (applies to ALL runs)
config/universe.yaml    # Universe definition (shared)
```

These are **global settings**, not module-specific. Co-locating with module code doesn't improve semantics — `config/risk.yaml` clearly means "system-wide risk limits."

### 2. Breaking Python Conventions for Minimal Gain

**Python convention for infrastructure:**
```
src/package/module/     # Source code
tests/module/           # Tests mirror src structure
config/                 # Global configuration
```

**Breaking this convention requires:**
- Custom pytest configuration (testpaths)
- IDE configuration (where to find tests)
- More complex config loading (scan subdirs)

**Gain for strategies:** HIGH (cohesion, git history, shareability, README as draft)

**Gain for infrastructure:** LOW (what do you actually get from co-locating tests?)

### 3. Mental Mapping Argument is Weak for Infrastructure

**Strategies (STRONG alignment):**
```
Mental model:    "I'm working on pullback strategy"
Physical action: cd strategies/pullback/
Contents:        README (draft) + code + configs + tests
Benefit:         ✅ Everything in one place, matches how you think
```

**Infrastructure (WEAK alignment):**
```
Mental model:    "I'm fixing the risk engine"
Current action:  cd src/serenity/risk/
Proposed action: cd src/serenity/risk/  (same directory!)
Benefit:         ❓ What actually changed?
```

**You'd still jump between files** (`engine.py`, `sizing.py`, `heat.py`) — just like strategies jump between files. The difference is **strategies multiply (10+ directories), infrastructure doesn't (3-4 files in one module).**

### 4. No Multiplication = Organization Less Critical

**Strategies:**
- 5-10+ strategies in production
- Each in its own directory
- Organization critical (easy to find "pullback" among 10 strategies)

**Infrastructure:**
- 1 risk engine (in `src/serenity/risk/`)
- 1 backtest engine (in `src/serenity/backtest/`)
- 1 data pipeline (in `src/serenity/data/`)
- Organization less critical (only 8-10 top-level modules total)

---

## Microservices Evolution: Not Applicable Yet

**User's hypothesis:** "This will evolve into microservices architecture"

**Microservices work when:**
- Each service is independently deployable
- Each has its own lifecycle
- Each can scale independently
- Clear boundaries

### Strategies ARE Like Microservices

- ✅ Independently deployable (turn on/off individual strategies)
- ✅ Own lifecycle (draft → lab → paper → live)
- ✅ Clear boundaries (doesn't affect other strategies)
- ✅ Can add/remove without touching system

**Subdirectory organization is good preparation for this.**

### Infrastructure Modules ARE NOT Like Microservices

- ❌ Can't deploy risk engine without backtest engine
- ❌ Shared lifecycle (all part of same system release)
- ❌ Tightly coupled (backtest calls risk, risk calls data)
- ❌ Must all be present for system to work

**If you move to microservices later (Stage 3, $100k+ capital, cloud deployment):**

Likely split:
```
Data Service       (REST API for market data)
Risk Service       (gRPC for position sizing)
Scanner Service    (scheduled job, generates signals)
Executor Service   (scheduled job, places orders)
Strategy Services  (each strategy as independent service)
```

**BUT:** That's a **deployment architecture** change, not a **codebase organization** change.

You can refactor from current structure to microservices when needed. Current Python package structure doesn't prevent this — in fact, it's easier to extract services from well-organized modules than from scattered subdirectories.

---

## Counter-Proposal: Module-Level READMEs

**Get mental mapping benefit WITHOUT breaking Python conventions:**

### Add __README__.md to Each Module

```
src/serenity/risk/
  ├── __README__.md              # ✅ ADD THIS
  ├── engine.py
  ├── sizing.py
  ├── heat.py
  └── clustering.py

config/risk.yaml             # Global config stays here
tests/risk/test_*.py         # Tests stay here
```

**__README__.md template:**
```markdown
# Risk Management Module

**Purpose:** Position sizing, heat management, and portfolio-level risk controls

---

## Components

**engine.py** — Main RiskEngine class (6-step pipeline)
**sizing.py** — Position sizing logic (R-based, ATR stops)
**heat.py** — Heat calculation and limits
**clustering.py** — Cluster analysis (sector/correlation)

---

## Configuration

See: `config/risk.yaml`
- max_risk_per_trade_pct (1% for Stage 1)
- max_heat_r (5R total portfolio heat)
- max_cluster_heat_r (3R per cluster)

---

## Tests

See: `tests/risk/`
- test_engine.py (18 tests, 86% coverage)
- test_sizing.py
- test_heat.py

---

## Usage

```python
from serenity.risk import RiskEngine

engine = RiskEngine(config)
decision = engine.evaluate(signal, portfolio_state)
```

---

## Architecture

[Diagram or description of 6-step pipeline]
```

**Benefits:**
- ✅ Mental mapping (open module, read README, understand structure)
- ✅ Documentation co-located with code
- ✅ Preserves Python conventions (configs in `config/`, tests in `tests/`)
- ✅ No import path changes
- ✅ No pytest config changes
- ✅ IDE support intact
- ✅ Zero complexity (just add files)

---

## Comparison Table

| Dimension | Strategies (Subdirs) | Infrastructure (Subdirs) | Infrastructure (READMEs) |
|-----------|---------------------|-------------------------|-------------------------|
| **Cohesion** | ✅ High (all in one place) | ⚠️ Same as current | ✅ High (README guides) |
| **Mental mapping** | ✅ Strong | ❌ Weak (still same dir) | ✅ Strong (README explains) |
| **Python conventions** | ✅ Hybrid preserves | ❌ Breaks (tests in src/) | ✅ Fully preserved |
| **Config semantics** | ✅ Instance-specific | ❌ Global config co-located | ✅ Global stays in config/ |
| **Multiplication** | ✅ Matters (10+ strategies) | ❌ Doesn't matter (singleton) | ✅ N/A |
| **Microservices-ready** | ✅ Independent units | ❌ Tightly coupled | ✅ Can refactor later |
| **Complexity** | ⚠️ Custom config loader | ⚠️ Breaks pytest, IDE | ✅ Zero complexity |
| **Shareability** | ✅ Tar one dir | ❌ Not applicable | ❌ N/A (don't share infra) |
| **Git history** | ✅ Cohesive per strategy | ⚠️ Same as current | ⚠️ Same as current |

**Winner:** Infrastructure (READMEs) — mental mapping benefit without breaking conventions

---

## Decision: Two-Tier Module Organization

### Tier 1: Strategies (Self-Contained Subdirectories)

```
src/serenity/strategies/
  ├── base.py
  ├── registry.py
  ├── pullback/
  │   ├── __init__.py
  │   ├── __README__.md               # Draft (hypothesis in plain English)
  │   ├── strategy.py             # Implementation
  │   ├── config.yaml             # Base params
  │   ├── config_aggressive.yaml  # Variation 1
  │   └── config_conservative.yaml
  └── breakout/
      ├── __init__.py
      ├── __README__.md
      ├── strategy.py
      └── config.yaml

tests/strategies/
  ├── pullback/
  │   └── test_strategy.py
  └── breakout/
      └── test_strategy.py
```

**Why:**
- Strategies multiply (5-10+ in production)
- Each is independent with own lifecycle
- High cohesion benefit
- README serves as Tier 0 (draft before code)
- Config variations co-located
- Meaningful git history per strategy

---

### Tier 2: Infrastructure (Module READMEs Only)

```
src/serenity/
  ├── core/
  │   ├── __README__.md              # Module overview
  │   └── ...
  ├── data/
  │   ├── __README__.md
  │   ├── providers/
  │   ├── cleaning/
  │   ├── storage/
  │   └── serving/
  ├── risk/
  │   ├── __README__.md
  │   ├── engine.py
  │   ├── sizing.py
  │   └── ...
  ├── backtest/
  │   ├── __README__.md
  │   ├── engine.py
  │   └── ...
  ├── analytics/
  │   ├── __README__.md
  │   └── ...
  └── strategies/               # Tier 1 (subdirectories)

config/
  ├── risk.yaml                 # Global configs stay here
  ├── backtest.yaml
  ├── universe.yaml
  └── ...

tests/
  ├── risk/                     # Tests stay here (mirror src/)
  ├── backtest/
  ├── data/
  └── strategies/               # Tier 1 (mirror subdirs)
```

**Why:**
- Infrastructure is singleton (1 risk engine, 1 backtest engine)
- Tightly coupled (can't deploy separately)
- Global configs (apply to all strategies)
- Python conventions preserved (pytest, IDE support)
- README provides mental mapping benefit
- No complexity overhead

---

## __README__.md Template for Infrastructure Modules

```markdown
# [Module Name]

**Purpose:** [One-line description]

---

## Components

**file1.py** — [Brief description]
**file2.py** — [Brief description]
**subdir/** — [Brief description]

---

## Configuration

See: `config/[module].yaml`
- [Key setting 1]
- [Key setting 2]
- [Key setting 3]

---

## Tests

See: `tests/[module]/`
- [Test coverage stats]
- [Key test files]

---

## Usage

```python
from serenity.[module] import [MainClass]

# Example usage
```

---

## Architecture

[Diagram, data flow, or component interaction description]

---

## Related Modules

- **[Module1]:** [How they interact]
- **[Module2]:** [How they interact]
```

---

## Implementation Plan

### Phase 1: Add READMEs to Infrastructure Modules

For each module in `src/serenity/`:
1. Create `__README__.md` using template above
2. Document components, configuration, tests
3. Add usage examples
4. Add architecture diagram/description

**Modules to document:**
- `core/` — Base models, enums, events, time utils
- `data/` — Data pipeline (fetch → clean → store → serve)
- `risk/` — Position sizing, heat management, clustering
- `backtest/` — Event-driven backtest engine
- `analytics/` — Charts and reports
- `journal/` — Trade journaling
- `universe/` — Universe building

**Defer:** `strategies/` (will be replaced with subdirectory structure per D-027)

### Phase 2: Strategy Subdirectory Migration (When Onboarding First Strategy)

Apply D-027 when creating first new strategy:
1. Create `src/serenity/strategies/[name]/` subdirectory
2. Add __README__.md (draft — hypothesis in plain English)
3. Implement `strategy.py`
4. Create config variations (`config.yaml`, `config_aggressive.yaml`, etc.)
5. Create `tests/strategies/[name]/test_strategy.py`

**Don't migrate archived strategies** — leave in archive/, apply to new ones only.

---

## Why Mental Mapping Works for Strategies, Not Infrastructure

**Mental models:**

| Task | Mental Model | Physical Location | Match? |
|------|--------------|-------------------|--------|
| **Working on pullback strategy** | "I'm working on pullback" | `strategies/pullback/` | ✅ Perfect |
| **Adding breakout strategy** | "I'm adding breakout" | `strategies/breakout/` | ✅ Perfect |
| **Fixing risk engine** | "I'm fixing the risk engine" | `src/serenity/risk/` | ✅ Already matches |
| **Updating backtest** | "I'm updating backtest" | `src/serenity/backtest/` | ✅ Already matches |

**Infrastructure mental models already align with current structure.** The benefit comes from __README__.md (understanding module), not from reorganizing files.

---

## Related Decisions

- D-027: Strategy directory structure (hybrid subdirectories)
- D-015: Three tiers of strategy changes (Tier 0 = __README__.md draft)

---

## User Feedback

**User's question:** "Can we extend strategy subdirectory approach to infrastructure modules for mental mapping?"

**Analysis:** Mental mapping is excellent reasoning for strategies (multiply, independent, clear lifecycle) but doesn't apply to infrastructure (singleton, tightly coupled, global configs).

**User's response:** "This sounds logical, agree with the recommendation."

---

## Conclusion

**Two-tier approach:**

1. **Strategies** → Self-contained subdirectories (high cohesion benefit, multiply)
2. **Infrastructure** → Module READMEs only (mental mapping benefit, preserve conventions)

**Key insight:** Not all modules are created equal. Strategies are first-class entities with independent lifecycles. Infrastructure modules are interconnected system components. Organize accordingly.
