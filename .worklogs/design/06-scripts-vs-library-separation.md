# Scripts vs Library Separation — Why scripts/ Lives at Root

**Created:** 2026-03-02
**Status:** Design rationale — Current structure validated
**Context:** Why do scripts live at project root (`scripts/`) instead of inside the package (`src/serenity/cli/`)?

---

## The Question

Should executable entry points (CLI scripts) be:
- **Option A:** At project root in `scripts/`
- **Option B:** Inside the package as `src/serenity/cli/`

**Current structure:**
```
project-serenity/
├── src/serenity/          # Library code
│   ├── core/
│   ├── data/
│   ├── risk/
│   ├── backtest/
│   └── strategies/
├── scripts/               # Entry points (at root)
│   ├── backtest_run.py
│   ├── ingest_data.py
│   └── diagnose_strategy.py
└── notebooks/             # Jupyter notebooks
```

---

## The Key Difference

```
src/serenity/     ← LIBRARY (reusable modules)
scripts/          ← APPLICATIONS (entry points that USE the library)
```

**Think of it this way:**
- `src/serenity/` = The engine, transmission, brakes (reusable components)
- `scripts/` = The steering wheel and pedals (how you drive the car)

---

## Why Scripts Live at Root (Option A)

### 1. Separation of Concerns

**Library code (src/serenity/):**
```python
# src/serenity/backtest/engine.py
class BacktestEngine:
    def run(self, data, start, end):
        """Reusable backtest logic"""
        # Core system functionality
        # Pure logic, no I/O assumptions
```

**Application code (scripts/):**
```python
# scripts/backtest_run.py
from serenity.backtest.engine import BacktestEngine
from serenity.config.loader import load_config
import argparse

# CLI-specific code:
# - Parse command-line arguments
# - Load config from disk
# - Print results to terminal
# - Save charts to files
# - Handle user interaction
```

**The script is a *consumer* of the library, not part of it.**

**Library provides capabilities.** Scripts provide interfaces.

---

### 2. Multiple Entry Points, Same Library

You might have different ways to run the same core logic:

```
scripts/
├── backtest_run.py         # CLI: python scripts/backtest_run.py
├── ingest_data.py          # CLI: python scripts/ingest_data.py
├── diagnose_strategy.py    # CLI: python scripts/diagnose_strategy.py

notebooks/                   # Jupyter notebooks (also use serenity library)
├── strategy_research.ipynb
└── backtest_analysis.ipynb

future/
├── web_dashboard.py        # Streamlit app (also uses serenity library)
├── api_server.py           # REST API (also uses serenity library)
├── night_scanner.py        # Daemon (4:30 PM signal generation)
└── morning_executor.py     # Daemon (9:25 AM order execution)
```

**All of these use `src/serenity/` but have different interfaces:**
- CLI scripts → terminal output, argparse, files
- Notebooks → interactive analysis, plots inline
- Web dashboard → Streamlit UI, browser
- API server → JSON responses, HTTP
- Daemons → scheduled execution, logging

**The library stays clean and focused.** Each interface lives in its own execution context.

---

### 3. Packaging & Distribution

If you ever package Serenity for others (or even for yourself on multiple machines):

**Library goes to site-packages:**
```bash
pip install serenity-trading

# Installs to:
/usr/lib/python3.x/site-packages/serenity/
  ├── core/
  ├── data/
  ├── risk/
  ├── backtest/
  └── strategies/
```

**Scripts can become console entry points:**
```toml
# pyproject.toml
[project.scripts]
serenity-backtest = "serenity.cli.backtest:main"
serenity-ingest = "serenity.cli.ingest:main"
serenity-scan = "serenity.cli.scan:main"

# After install:
$ serenity-backtest --config config/  # Command available globally
$ serenity-ingest AAPL MSFT GOOGL
$ serenity-scan --date 2024-03-02
```

**Or scripts stay local for development:**
- Library gets installed (reusable across projects)
- Scripts stay in project directory (project-specific workflows)

**Library is reusable, scripts are execution contexts.**

---

### 4. Testing Strategy

**Library code (unit tests):**
```python
# tests/backtest/test_engine.py
def test_backtest_engine_exits():
    """Test that stop losses work correctly"""
    engine = BacktestEngine(...)
    result = engine.run(...)
    assert result.trades[0].exit_reason == ExitReason.STOP_LOSS
```

**Focus:** Does the logic work? Pure functionality testing.

**Script code (integration/e2e tests):**
```python
# tests/integration/test_cli.py
def test_backtest_run_script():
    """Test the full CLI workflow"""
    result = subprocess.run([
        "python", "scripts/backtest_run.py",
        "--config", "config/",
        "--start", "2023-01-01"
    ])
    assert result.returncode == 0
    assert Path("output/equity_curve.png").exists()
```

**Focus:** Does the CLI interface work? Are files created? Are args parsed correctly?

**Different testing concerns:**
- Library: Does the logic work?
- Scripts: Does the CLI interface work? Does the workflow complete?

---

### 5. Clear Dependency Direction

```
scripts/backtest_run.py
  │
  ├─ imports from serenity.backtest
  ├─ imports from serenity.config
  ├─ imports from serenity.data
  └─ imports from serenity.analytics

src/serenity/backtest/
  │
  └─ NEVER imports from scripts/
```

**One-way dependency:** Scripts depend on library. Library never depends on scripts.

This prevents circular dependencies and keeps the library clean.

**If library imported from scripts:**
- Library becomes coupled to specific interfaces
- Can't reuse library in different contexts
- Testing becomes harder (coupled to CLI)

---

## Real-World Analogies

### Django
```
django/                    # Library (framework code)
  ├── core/
  ├── db/
  └── views/

manage.py                  # Script (uses Django library)
```

You don't import `manage.py` from Django internals. You run it as an entry point.

### pytest
```
src/pytest/                # Library (testing framework)
  ├── main.py
  ├── fixtures.py
  └── ...

pytest (command)           # Entry point (uses library)
```

The `pytest` command uses the library, but the library doesn't know about the command.

### Flask
```
flask/                     # Library (web framework)
  ├── app.py
  ├── routing.py
  └── ...

your_app.py               # Application (uses Flask)
```

Your application imports Flask, not the other way around.

### Serenity (this project)
```
src/serenity/              # Library (strategies, risk, backtest)
  ├── strategies/
  ├── risk/
  └── backtest/

scripts/                   # Applications (use the library)
  ├── backtest_run.py
  └── ingest_data.py
```

Scripts import from serenity. Serenity never imports from scripts.

---

## Alternative: Everything in src/

**Some projects do this:**
```
src/serenity/
  ├── core/
  ├── data/
  ├── risk/
  ├── backtest/
  └── cli/                 # Scripts here instead
      ├── __init__.py
      ├── backtest.py
      ├── ingest.py
      └── __main__.py      # Makes package executable
```

**Then you can:**
```bash
python -m serenity.cli.backtest --config config/
# Or if __main__.py is set up:
python -m serenity --backtest --config config/
```

**Pros:**
- Everything bundled together
- Can do `python -m serenity` to run main CLI
- Package is "batteries included" (library + CLI in one)

**Cons:**
- CLI code gets installed with library (bloat if distributing)
- Mixes concerns (library logic + CLI interface)
- Harder to have multiple interfaces (CLI + web + notebook + daemons)
- Library depends on CLI dependencies (argparse, click, etc.)
- Can't easily swap CLI frameworks (argparse → click → typer)

---

## Comparison Table

| Aspect | Option A: scripts/ at root | Option B: src/serenity/cli/ |
|--------|---------------------------|----------------------------|
| **Separation** | ✅ Clear (library ≠ interface) | ❌ Mixed (library + interface) |
| **Multiple interfaces** | ✅ Easy (CLI, web, notebook, daemon) | ⚠️ Harder (all in same package) |
| **Packaging** | ✅ Library separate from scripts | ❌ Scripts bundled with library |
| **Testing** | ✅ Unit (library) vs E2E (scripts) | ⚠️ Coupled testing |
| **Dependencies** | ✅ One-way (scripts → library) | ⚠️ Bidirectional risk |
| **Reusability** | ✅ Library reusable anywhere | ⚠️ Library tied to CLI |
| **Execution** | `python scripts/backtest_run.py` | `python -m serenity.cli.backtest` |

**Winner for Serenity:** Option A (scripts/ at root)

---

## Why This Matters for Serenity

### Current State (Phase 1)
- CLI scripts for backtesting
- Jupyter notebooks for research
- Both use the same library

### Future State (Phase 2-3)
- CLI scripts (backtest, data ingestion)
- **Night scanner daemon** (4:30 PM, generates signals)
- **Morning executor daemon** (9:25 AM, places orders)
- **Streamlit dashboard** (portfolio monitoring)
- **REST API** (query positions, metrics)
- **Jupyter notebooks** (research, analysis)

**All of these need access to the library:**
```python
from serenity.strategies import Strategy
from serenity.risk import RiskEngine
from serenity.backtest import BacktestEngine
from serenity.data import DataService
```

**None of these should be part of the library itself.**

If you bundled CLI into `src/serenity/cli/`, you'd soon have:
```
src/serenity/
  ├── cli/          # CLI scripts
  ├── web/          # Web dashboard
  ├── api/          # REST API
  ├── daemons/      # Scanner + executor
  └── notebooks/    # Jupyter notebooks???
```

**This is wrong.** These are all **applications that use the library**, not library components.

---

## Practical Example

**Library (pure logic):**
```python
# src/serenity/backtest/engine.py
class BacktestEngine:
    def run(self, data, start, end) -> BacktestResult:
        # Pure logic, no I/O
        # Doesn't print, doesn't save files, doesn't know about CLI
        return BacktestResult(trades=..., equity_curve=...)
```

**CLI Script (terminal presentation):**
```python
# scripts/backtest_run.py
from serenity.backtest.engine import BacktestEngine
from serenity.analytics.reports import format_metrics
from serenity.analytics.charts import plot_equity_curve
import argparse

# Parse CLI args
parser = argparse.ArgumentParser()
parser.add_argument("--config", required=True)
args = parser.parse_args()

# Load config, run engine
result = engine.run(data, start, end)

# CLI-specific presentation:
print(format_metrics(result.metrics))           # Print to terminal
plot_equity_curve(result.equity_curve, "output/equity.png")  # Save chart
```

**Web Dashboard (web presentation):**
```python
# future/web_dashboard.py
from serenity.backtest.engine import BacktestEngine
import streamlit as st

# Same library, different presentation:
result = engine.run(data, start, end)

# Web-specific presentation:
st.title("Backtest Results")
st.metric("Win Rate", f"{result.metrics.win_rate:.1%}")
st.line_chart(result.equity_curve)
```

**Night Scanner Daemon (scheduled execution):**
```python
# future/night_scanner.py
from serenity.strategies import Strategy
from serenity.risk import RiskEngine
from serenity.data import DataService
import schedule

def scan_for_signals():
    """Run at 4:30 PM every weekday"""
    data = data_service.get_latest()

    for strategy in strategies:
        signals = strategy.compute_signals(data, today)

        for signal in signals:
            decision = risk_engine.evaluate(signal, portfolio_state)
            if decision.approved:
                db.save_pending_signal(signal, decision)

    logger.info(f"Scan complete: {len(approved)} signals saved")

schedule.every().weekday.at("16:30").do(scan_for_signals)
```

**Same library (`serenity.backtest`, `serenity.strategies`, `serenity.risk`), different interfaces.**

That's why they live separately.

---

## Decision

**Keep scripts/ at project root.**

**Rationale:**
1. ✅ Clean separation (library vs applications)
2. ✅ Enables multiple interfaces (CLI, web, daemons, notebooks)
3. ✅ Library stays pure and reusable
4. ✅ One-way dependencies (scripts → library, never reverse)
5. ✅ Future-proof for Phase 2-3 (paper trading, live trading, monitoring)

**Implementation:**
- Current structure is correct — no changes needed
- Continue adding new entry points to `scripts/` or dedicated directories (`daemons/`, `web/`)
- Never import from `scripts/` in `src/serenity/` code

**When to add CLI inside package:**
- Never for this project (personal trading system with multiple interfaces)
- Only for public libraries intended as CLI tools (e.g., `black`, `pytest`, `mypy`)

---

## Summary

| Aspect | src/serenity/ | scripts/ |
|--------|---------------|----------|
| **Purpose** | Reusable library components | Executable entry points |
| **Contains** | Core logic (strategies, risk, backtest) | CLI interfaces, arg parsing, I/O |
| **Importable** | Yes (`from serenity.risk import RiskEngine`) | No (executed directly) |
| **Testable via** | Unit tests (isolated logic) | Integration tests (full workflow) |
| **Used by** | Scripts, notebooks, web apps, daemons | End users (command line) |
| **Changes when** | Logic/features change | Interface/UX changes |
| **Depends on** | Only stdlib + third-party libs | serenity library + presentation libs |

**Bottom line:** `scripts/` are **applications that use your library**, not part of the library itself. This keeps the core clean and enables multiple interfaces (CLI, web, notebooks, daemons) without cluttering `src/serenity/`.

**Current structure is architecturally sound.** Keep it this way.

---

## Related Decisions

- Project structure (implicit in initial setup)
- D-027: Strategy directory structure (self-contained modules)
- D-028: Two-tier module organization (library vs documentation)

---

## Future Execution Contexts (Phase 2-3)

All of these will use the `serenity` library but live outside `src/serenity/`:

```
scripts/
├── backtest_run.py         # CLI backtest runner
├── ingest_data.py          # CLI data ingestion
└── diagnose_strategy.py    # CLI strategy diagnostics

daemons/                     # Phase 2 (Paper Trading)
├── night_scanner.py        # 4:30 PM signal generation
└── morning_executor.py     # 9:25 AM order execution

web/                         # Phase 2-3 (Monitoring)
├── dashboard.py            # Streamlit portfolio dashboard
└── api.py                  # REST API for querying system

notebooks/                   # Research & Analysis
├── strategy_research.ipynb
└── backtest_analysis.ipynb
```

**All import from `serenity`, none are part of `serenity`.**
