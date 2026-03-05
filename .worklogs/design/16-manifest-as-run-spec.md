# Manifest as Run Spec — CLI-Internal vs. Parameter-Driven Creation

**Status:** Deferred — future refactoring candidate
**Date:** 2026-03-04
**Decision reference:** D-046

---

## Context

Every backtest or walk-forward run currently produces a manifest — a structured record capturing the inputs, config snapshot, output paths, and result summary for that run. Manifests exist to make runs reproducible and auditable.

The question this doc addresses: **where and how should a manifest be created?**

Currently, manifest creation is a side-effect of each CLI script. The alternative is to make a manifest (or a `RunSpec`) a first-class object that the caller constructs and passes into the engine.

---

## Current Approach — CLI-Internal Creation

Each CLI script (`backtest.py`, `grid_runner.py`, `walk_forward.py`) follows this flow:

```
CLI reads args
    → resolves configs (strategy config, model config, system config)
    → creates manifest inline (Manifest object constructed here)
    → runs backtest/grid/walk-forward
    → updates manifest with results
    → writes manifest to disk
```

The manifest is born inside the CLI, lives through the run, and is persisted at the end. It is a side-effect of invoking a CLI script.

---

## Proposed Approach — Parameter-Driven Creation (RunSpec Pattern)

The alternative inverts this flow:

```
Caller constructs RunSpec/manifest object
    → passes RunSpec to engine function (or CLI as a structured parameter)
    → engine runs using RunSpec as its specification
    → engine updates RunSpec with results
    → caller persists or inspects the RunSpec
```

Under this model, the CLI becomes a thin wrapper:

```
CLI reads args
    → builds RunSpec from args + resolved configs
    → calls engine(run_spec)
    → persists result
```

The engine no longer knows about arg parsing or config resolution. It only knows about RunSpec. A programmatic caller (e.g., a batch orchestrator) can build a RunSpec directly without going through a CLI.

---

## Trade-Off Table

| Dimension | Current (CLI-internal) | Proposed (RunSpec parameter) |
|---|---|---|
| Simplicity | High — one place does everything | Medium — adds a RunSpec construction layer |
| Programmatic use | Low — batch callers must shell out or re-parse | High — callers construct RunSpec directly |
| Testability | Medium — tests must mock CLI args | High — tests inject RunSpec directly into engine |
| Separation of concerns | Low — CLI mixes config resolution, manifest creation, and execution | High — CLI builds spec, engine executes spec |
| Batch/orchestration use | Poor — each run re-parses its own context | Clean — orchestrator builds N RunSpec objects and dispatches |
| Implementation overhead | None — already done | Moderate — requires RunSpec dataclass/schema + refactor of all three CLIs |

---

## When This Matters

The current approach is adequate when a human or script invokes a single run via CLI. The friction becomes apparent when a **rolling-window orchestrator** or **batch runner** needs to launch many runs programmatically — for example, expanding walk-forward windows, running a grid over multiple date ranges, or parallelising strategy comparisons.

In that scenario, having each run re-resolve its own args and construct its own manifest internally means:
- The orchestrator has no single place to inspect or validate run specs before dispatch
- Parallelism is harder to reason about (each subprocess re-parses everything)
- Testing the orchestrator requires either mocking CLI invocations or duplicating config resolution logic

The RunSpec pattern solves all three: the orchestrator builds and validates all specs upfront, then dispatches them to a stateless engine function.

---

## Recommendation

**Defer.** The current CLI-internal approach is correct for a single-entrypoint CLI workflow, which is what Serenity uses today. Introducing the RunSpec layer now would add complexity without any immediate payoff.

Revisit this design when a programmatic batch runner or rolling-window orchestrator is introduced. That use case will drive the design naturally — the pain of the current approach will be obvious at that point, and the right shape of RunSpec will be clear from the orchestrator's needs.

Do not refactor preemptively.

---

## Trigger for Revisit

Revisit this design when implementing any of the following:

- A rolling-window backtesting orchestrator that launches >1 run programmatically
- A parallel grid runner that dispatches runs to worker processes
- Any component that needs to inspect or validate a run's full specification before the run executes

**See also:** D-046 in `.worklogs/01-decisions-log.md`
