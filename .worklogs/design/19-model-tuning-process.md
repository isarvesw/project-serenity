# Model Tuning Process — From Stress Test to Next Candidate

**Status:** CONFIRMED — RF spike validated (2026-03-04). WF mandatory before hypothesis retirement (from h06, 2026-03-05).

**Created:** 2026-03-04

**Related:**
- [design/15-ml-optimization-and-analysis.md](15-ml-optimization-and-analysis.md) — RF spike design
- [design/18-regime-aware-param-sensitivity.md](18-regime-aware-param-sensitivity.md) — regime-sliced grid analysis
- thesis: `docs/thesis/04_RISK_MANAGEMENT.md`

---

## Purpose

Define the repeatable process for moving from a validated model (e.g. m003) to the next candidate (e.g. m004).

This is not a mechanical optimisation system. It is a structured research process that combines quantitative signal (RF importance) with human judgement (hypothesis formation). The output of this process is a single, well-reasoned hypothesis — not a ranked list of parameter tweaks to batch-apply.

---

## Process Diagram

```
Stress test (BT + WF across regimes)
        |
        v
RF spike --> parameter importance ranking
        |  validate: does ranking make intuitive sense?
        v
Hypothesis formation (1 change per candidate)
        |  named m003_h01, m003_h02, m003_h03 ...
        |  manually added to hypothesis tier in model-registry.yaml
        v
Grid sweep per candidate (IS)
        |
        v
Walk-forward per candidate (OOS gate)
        |
        v
m003_h01, m003_h02, m003_h03 (hypothesis tier in registry)
        |  one passes OOS gate
        v
promoted as m004 (active tier in registry)
```

---

## Model Registry Tiers

The model registry (`config/strategies/pullback/model-registry.yaml`) uses four tiers. Each tier has a specific meaning and governance rule.

### Current tiers

**active**
The current production candidate(s). A model in this tier is the one being traded or deployed. There is normally one active model at a time per strategy.

**reference**
Validated models kept as historical baselines. These have passed their OOS gate but are no longer actively traded. They are never deleted — they exist so filter contribution and regime sensitivity can be measured against a clean baseline.

**hypothesis**
Controlled experiments derived from a parent model. Each entry represents one specific change being tested. Entries in this tier are manually added when an experiment begins. The CLI never writes to this file. Key fields per entry:
- `parent`: which promoted model this derives from (e.g. `pullback_m003`)
- `hypothesis`: the specific claim being tested, one sentence
- `param_change`: exact delta from the parent config (field: old value → new value)
- `status`: `in_progress` | `passed` | `failed`
- `oos_expectancy_r`: filled in when the OOS run completes

**retired**
Hypothesis entries that ran the full OOS gate and failed. They are moved here from the hypothesis tier with a `failure_reason` note. Never deleted — failed experiments are institutional memory. Knowing what does not work is as valuable as knowing what does.

### Future tiers

**paper** and **live** tiers will be added when those stages begin. They are not defined yet.

### Naming convention

Hypothesis entries follow the pattern: `{parent_model_id}_h{sequence}`.

Examples:
- `pullback_m003_h01` — first hypothesis derived from m003
- `pullback_m003_h02` — second hypothesis derived from m003
- `pullback_m003_h03` — third hypothesis derived from m003

The sequence is per-parent, not global. If m004 is later promoted and spawns its own experiments, they start at `pullback_m004_h01`.

### Key governance rules

- Hypothesis entries are **manually added** to the registry when an experiment begins — never written by a CLI command or script.
- A hypothesis **graduates to active or reference** only after passing the OOS gate. At that point it is promoted as the next sequential model ID (e.g. m003 → m004). The hypothesis entry is removed from the hypothesis tier and a new promoted entry is added under active.
- A hypothesis that **fails the OOS gate** moves to the retired tier with a `failure_reason` note.
- The `parent` field on every hypothesis entry **preserves lineage** — it must always trace back to a promoted model ID.
- The registry is the **single source of truth** for what has been tested and what the outcome was.

---

## Phase 1: Stress Test Current Model

**Goal:** Understand *where* and *why* the model fails, not just that it fails.

**Steps:**
- Run BT across regime windows (bear, recovery, bull, full period)
- Run WF with multiple IS/OOS splits
- Document failure modes by category: regime-specific, parameter-driven, structural

**Output:** A set of documented failure modes that inform what to investigate in Phase 2.

Without this step, Phase 2 has no target. RF importance on a model that performs well everywhere is noise. RF importance on a model with a known 2025-chop problem is signal.

---

## Phase 2: RF Parameter Importance Spike

**Goal:** Rank parameters by how much they explain performance variance, sliced by regime.

**Steps:**
- Run regime-sliced grid sweeps (same parameter grid, different regime windows)
- Build results matrix: combo x regime -> expectancy_r
- Fit `RandomForestRegressor` (target = expectancy_r, features = parameter values)
- Extract feature importances per regime window
- Validate: does the importance ranking agree with first-principles intuition?

**Decision rule:**
- If ranking agrees with intuition: use as primary input to hypothesis formation
- If ranking disagrees: treat as one signal among several, investigate discrepancies before proceeding

**Output:** Ranked parameter list with cross-regime importance scores.

### Caveats to always keep in mind

- RF importance = variance explained in the IS sample, not causal mechanism
- Importance rank does not give direction — it does not tell you whether to increase or decrease a parameter
- Parameters with underrepresented ranges in the grid will have underestimated importance
- This is entirely IS analysis — OOS validation remains the promotion gate and cannot be skipped

---

## Phase 3: Hypothesis Formation

**Goal:** Translate the importance ranking into a single, testable, justified hypothesis per candidate.

**Constraints:**
- One change per candidate. If you change three things, you cannot attribute any improvement or degradation to a specific change.
- Each hypothesis must be backed by two independent inputs: RF importance rank AND first-principles intuition. A parameter that ranks high in RF but has no intuitive explanation should be flagged, not acted on.
- Write the hypothesis explicitly before running any grid.

**Hypothesis format:**

> "We believe changing [parameter] from [current value / range] to [proposed value / range] will improve [specific failure mode] because [mechanism]."

**Examples of well-formed hypotheses:**

- "MA slope filter will improve regime sensitivity — MA period has high importance, slope threshold is not currently in the grid"
- "Tighter pullback range reduces false signals in choppy markets — pullback_pct has high importance, current max=0.08 may be too permissive"
- "Regime filter gates out 2025-style chop — use_regime_filter has high importance but is currently off in m003"

**Examples of poorly-formed hypotheses (do not proceed with these):**

- "Tune pullback_pct because it ranked #1" — no mechanism stated, no direction, no failure mode targeted
- "Sweep all top-5 parameters simultaneously" — violates one-change-per-candidate rule
- "RF says ATR period matters, so try ATR period 10-30" — direction unknown, range unjustified

**Output:** A written hypothesis per candidate, filed in the decisions log or a question file before any grid is run.

---

## Phase 4: Grid Sweep (IS Validation)

**Goal:** Validate the hypothesis in-sample across regime windows.

**Steps:**
- Run grid sweep for each candidate hypothesis across the relevant IS window
- Use the same regime-sliced windows from Phase 1 for comparability
- Identify top combos per regime window
- Do not cherry-pick combos that win in one regime at the expense of others

**Output:** Summary CSVs and manifests. Top combo(s) identified for OOS gate.

---

## Phase 5: Walk-Forward (OOS Gate)

**Goal:** Confirm that the IS improvement generalises out-of-sample.

**Steps:**
- Run WF for each hypothesis candidate
- OOS window must be strictly future relative to IS — no lookahead
- Evaluate across multiple WF windows, not just one

**Promotion criteria (all must hold):**
- OOS E(R) > 0 across multiple WF windows
- Does not significantly degrade performance in regimes where the current model works
- Risk ladder behaviour acceptable — candidate is not hitting defensive or kill-switch state constantly

**Walk-forward is mandatory before retirement.** A hypothesis is not retired — passed or failed — based on point backtests alone. Fixed-window OOS backtests (e.g. BT 2024, BT 2025) may be used as a cheap pre-screen to decide whether to invest compute in a full WF, but they are not a substitute for it. The retirement decision in the registry must reference WF results.

> **Rationale:** h03–h05 were retired based on point OOS backtests, not full WF. This was a process shortcut that makes their failure conclusions less rigorous. Going forward (from h06), all hypothesis retirements require WF. h03–h05 are marked in the registry as retired-by-point-OOS as an explicit exception.

Failing OOS is informative. Document the failure mode and return to Phase 3 with updated understanding. Do not iterate by tweaking and re-running OOS until something passes — that is OOS overfitting.

---

## Phase 6: Promotion

**If OOS gate passes:**
- Add to `config/strategies/pullback/model-registry.yaml` with next sequential model ID (m004, m005, ...)
- Document what changed and why in the decisions log
- Previous model stays in registry as `status: reference` — validated models are never deleted
- Archive the IS grid sweep results and WF manifests alongside the model entry

**If OOS gate fails:**
- Mark the candidate as `status: abandoned` in any associated plan or question file
- Document the failure mode — what the hypothesis predicted and what actually happened
- This is not wasted work. A well-documented failure eliminates a hypothesis and narrows the search space.

---

## When to Formalise

This process becomes the standard once the RF spike on m003 produces an importance ranking that:

1. Makes intuitive sense — high-importance parameters are ones domain knowledge says should matter (e.g. pullback_pct, MA period, ATR multiplier should rank higher than secondary filters)
2. Leads to at least one hypothesis that validates OOS

Until both conditions are met, treat this as a working draft. The process is only as trustworthy as the tool (RF importance) that feeds it.
