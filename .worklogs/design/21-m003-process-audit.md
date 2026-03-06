# m003 Research Process Audit

**Created:** 2026-03-06
**Status:** REFERENCE DOCUMENT — documents the full m003 research process as completed through 2026-03-05

**Purpose:** A self-contained record of everything done during the m003 hypothesis testing
cycle. Intended as institutional memory and a reusable template for future model development
cycles (m004 and beyond).

**Related:**
- `config/strategies/pullback/model-registry.yaml` — registry of all models and hypotheses
- `.worklogs/design/19-model-tuning-process.md` — the process definition that formalises this work
- `config/risk.yaml` — risk engine configuration
- `.worklogs/checkpoints/2026-03-05-191500.md` — final checkpoint for the m003 cycle

---

## 1. Full Pipeline Overview

End-to-end flow from raw data through model promotion.

```
+--------------------------------------------------------------------+
|                        DATA LAYER                                  |
|                                                                    |
|  yfinance API                                                      |
|      |                                                             |
|      v                                                             |
|  6-check cleaning pipeline                                         |
|      |                                                             |
|      v                                                             |
|  Parquet storage  (data/clean/daily/{SYMBOL}.parquet)              |
|      |                                                             |
|      v                                                             |
|  DataService  (serves OHLCV bars on request)                       |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                      UNIVERSE CONSTRUCTION                         |
|                                                                    |
|  S&P 500 constituent list                                          |
|      |                                                             |
|  Liquidity filters  ($2B+ mktcap, 1M+ vol, $10+ price)            |
|      |                                                             |
|  Ethical denylist  (tobacco, weapons, private_prisons)             |
|      |                                                             |
|  Restricted list  (AAPL — insider policy)                          |
|      |                                                             |
|  => liquid_sp500 universe  (~466 symbols after filters)            |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                        GRID SWEEP (IS)                             |
|                                                                    |
|  pullback_flatgrid.yaml                                            |
|    144 combos: ma_period x adx_filter x rsi_filter x              |
|                dual_ma x stop_method x target_r                   |
|    IS window: 2021-01-01 to 2023-12-31                             |
|    cli/grid_runner.py --grid pullback_flatgrid.yaml                |
|        |                                                           |
|        v                                                           |
|  Ranked CSV output                                                 |
|  Key findings: pullback_low > atr, ma=100-125, rsi_only helps      |
|        |                                                           |
|        v                                                           |
|  pullback_focusgrid.yaml                                           |
|    24 combos (actual): ma_period x rsi_filter x                   |
|                         stop_method x target_r                    |
|    (adx_filter=false fixed; dual_ma dropped)                      |
|    IS window: same 2021-2023                                       |
|    Confirms: ma=100, rsi=true, pullback_low, target=3.0R           |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                   MODEL PROMOTION: m003                            |
|                                                                    |
|  pullback_m003 config written:                                     |
|    ma_period=100, rsi_filter=true, pullback_low stop, 3R target    |
|    trailing activated at 3R                                        |
|                                                                    |
|  WF-1: IS=2021-2023, OOS=2024 => +2.591R  PASS                    |
|  WF-C: IS=2023-2024, OOS=2025 => -0.109R  WEAK                    |
|                                                                    |
|  Promoted as active model (2026-03-04)                             |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                     RF IMPORTANCE SPIKE                            |
|                                                                    |
|  Regime-sliced grid sweeps:                                        |
|    bear window (2022), recovery (2023), bull (2024), full period   |
|                                                                    |
|  RandomForestRegressor:                                            |
|    features = parameter values                                     |
|    target = expectancy_r per combo per regime                      |
|                                                                    |
|  Importance ranking (cross-regime mean):                           |
|    #1 ma_period     0.242                                          |
|    #2 target_r      0.178                                          |
|    #3 use_dual_ma   0.161                                          |
|    #4 use_adx_filt  0.148                                          |
|    #5 stop_method   0.145                                          |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                  HYPOTHESIS FORMATION CYCLE                        |
|                                                                    |
|  h01: ma_period 100 -> 75         (RF rank #1, shorter)           |
|  h01_2: ma_period 100 -> 120      (RF rank #1, longer)            |
|  h02: use_dual_ma false -> true   (RF rank #3)                    |
|  h03: stop pullback_low -> atr    (RF rank #5)                     |
|  h04: target_r 3.0 -> 2.5        (RF rank #2)                     |
|  h05: use_regime_filter -> true   (architectural — entry gate)     |
|  h06: atr_stop + 2.5R target      (combined h03+h04)              |
|  h07a: strategy-level regime gate (set_regime hook)                |
|  h07b: 4-stage SPY 50/200MA gate  (wrong_model: true)              |
|  h08: CHOPPY_BULL risk engine     (correct model per design/12)    |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                   HYPOTHESIS VALIDATION LOOP                       |
|                                                                    |
|  For each hypothesis:                                              |
|    1. YAML config written (or risk.yaml patched for h08)           |
|    2. Backtest IS (2021-2023) or OOS point BT (2024, 2025)         |
|    3. Walk-forward (mandatory from h06 onward)                     |
|    4. OOS gate check: E(R) > 0 across multiple WF windows          |
|    5. Registry updated (hypothesis tier -> passed/failed)          |
|    6. Retired or promoted                                          |
|                                                                    |
|  Result: h01, h01_2, h02, h03, h04, h05, h06, h07a, h07b RETIRED  |
|  Result: h08 PASSED OOS gate                                       |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                EXTENDED WALK-FORWARD (9 WINDOWS)                   |
|                                                                    |
|  IS=36mo, OOS=12mo, step=12mo, 2015-2026                          |
|  Reveals full-cycle structural behaviour of m003                   |
|                                                                    |
|  6 of 9 OOS windows positive. Avg OOS E(R) = +0.262R              |
|  Failures: 2020 (COVID crash), 2022 (full bear), 2023 (recovery)  |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|              FULL 10-YEAR BACKTEST (2015-2026)                     |
|                                                                    |
|  m003 + h08 risk engine                                            |
|  $10,000 -> $13,439 (+34% total, +2.69% annualized)               |
|  Sharpe: -0.13  MaxDD: 36.1%  MAR: 0.07                           |
|  Edge confirmed in bull regimes. Structural weakness in bear.      |
+--------------------------------------------------------------------+
         |
         v
+--------------------------------------------------------------------+
|                    REASSESSMENT / m004 OPEN                        |
|                                                                    |
|  Three paths identified for m004:                                  |
|    A. Accept regime sensitivity — portfolio-level mitigation        |
|    B. Fix drawdown structurally — stops, limits, kill switch        |
|    C. Rethink exits — 36% DD likely from held-through reversals    |
+--------------------------------------------------------------------+
```

---

## 2. Component Inventory

### Universe

**liquid_sp500** is the standard trading universe used for all m003 backtests and grid sweeps.
It starts from the S&P 500 constituent list and applies three layers of filters before any
backtest sees a symbol: (1) liquidity filters — market cap >= $2B, average daily volume >= 1M
shares, price >= $10; (2) the ethical denylist (see below); (3) the restricted list (see
below). After all filters, approximately 466 symbols remained in the first full-universe backtest
runs. The universe config refreshes monthly and lives at
`config/universes/liquid_sp500.yaml`.

**Config values:**
```
market_cap_min:        $2,000,000,000
avg_daily_volume_min:  1,000,000
price_min:             $10.00
source.base_list:      sp500
```

### Deny Lists

Two separate exclusion lists operate independently and compose at universe construction time.

**Ethical denylist** (`config/universes/ethical_denylist.yaml`) excludes symbols on ethical
or ESG grounds, organised into named categories: tobacco (MO, PM, BTI, VGR), weapons (LMT,
RTX, NOC), and private_prisons (GEO, CXW). Categories are explicit ticker lists, not
sector-level bans. Decision D-038 explains the rationale for symbol-level precision over
sector-level filtering.

**Restricted list** (`config/universes/restricted.yaml`) excludes symbols for compliance or
personal reasons. Currently contains only AAPL (insider trading policy). Applied before any
other filtering — the hardest gate in the stack.

Both lists are applied during universe construction in `UniverseBuilder` before any strategy
or backtest loop sees the symbol list.

### Strategy

**PullbackStrategy** (`src/serenity/domain/strategies/pullback/strategy.py`) implements a
momentum-pullback edge: buy when price pulls back to a moving average in an uptrend, with
quality filters to confirm the pullback is a temporary dip rather than a trend reversal.

Signal generation logic:
- Price must be above the trend MA (ma_period bars)
- RSI must be in pullback territory (configurable range, default 30-55)
- Optional ADX filter: trend strength gate
- Optional dual MA filter: secondary shorter-MA confirmation (not used in m003)
- Entry on next-bar open after conditions met
- Stop placed at pullback_low (or ATR-multiple, depending on config)
- Target at primary_target_r R from entry; trailing stop activates after activate_after_r

The strategy is a pure signal generator. It does not know about regimes, risk state, or
portfolio heat — those belong to the risk engine layer per D-033. From h06 onward, any
attempt to gate entries by regime was classified as "wrong model" per design/12.

### Model Configs

**m001** — The baseline "pure price action" model. Single MA100, pullback_low stop, 2.5R target.
No indicator filters (no RSI, no ADX). Serves as the clean baseline for measuring filter
contribution. Promoted 2026-03-02.

**m002** — Added dual MA (50/100), ADX trend gate, and RSI pullback quality gate. ATR stop
instead of pullback_low. 2.5R target. More filters than m001 but not grid-optimised — the
parameter values were chosen manually, not via sweep. Promoted 2026-03-02.

**m003** — Grid-optimised winner from the 144-combo flat grid + 24-combo focus grid, IS window
2021-2023. Key parameters: `ma_period=100`, `rsi_filter=true` (all other filters off),
`stop=pullback_low`, `target=3.0R` trailing (activates at 3.0R). The discovery that ADX hurts
and dual_MA eliminates all trades shaped the simplicity of m003 vs m002. OOS 2024: +2.591R.
OOS 2025: -0.109R. Promoted as active 2026-03-04.

Note: There is no separate pullback_m003.yaml file that was independently committed — m003
refers to the winner combo from the focusgrid as documented in the model-registry. The YAML
config files that exist are hypothesis variants (m003_h06, m003_h07a, m003_h07b) rather than
the base m003 itself.

### Overlays

Overlays are partial config patches applied at load time on top of a base model config.
They are designed to be strategy-agnostic — the same ATR stop overlay works for any strategy
with a `stop_rules.*` key path. Overlay taxonomy (D-049) defines seven groups: filter,
bracket (trade structure), risk, sizing, universe, execution, regime.

In the m003 cycle, overlays were used experimentally to test hypothesis configurations without
creating permanent named model files. Hypothesis configs like `pullback_m003_h06.yaml` are
model variants rather than pure overlays — they carry all parameters, not just the delta.

Current overlay status: strategy-level overlays (mix of filter and bracket) exist today.
Risk and sizing overlays require extending the overlay application logic to patch `config/risk.yaml`
fields. The full overlay system defined in D-034, D-035, and D-049 is the target architecture
but not yet fully implemented for risk-layer patches.

### Grid Sweep

**Flat grid** (`config/strategies/pullback/pullback_flatgrid.yaml`) is a full cross-product
sweep of the pullback parameter space. Six axes: `ma_period` in [75, 100, 125];
`use_adx_filter` in [true, false]; `use_rsi_filter` in [true, false]; `use_dual_ma` in
[true, false]; `stop_rules.method` in [pullback_low, atr_multiple];
`exit_rules.primary_target_r` in [2.0, 2.5, 3.0]. This produces exactly 144 combos
(3 x 2 x 2 x 2 x 2 x 3 = 144). Run on IS window 2021-01-01 to 2023-12-31 against the
liquid_sp500 universe using `cli/grid_runner.py`. Output is a ranked CSV.

Key findings: pullback_low stop dominated (atr_multiple had a bug that was fixed mid-process);
ma_period=100-125 outperformed 75; RSI filter alone helped; ADX always hurt; dual_MA was too
restrictive (eliminated all trades at some combos); target_r=3.0 appeared in most top combos.

**Focus grid** (`config/strategies/pullback/pullback_focusgrid.yaml`) is a targeted follow-up
sweep with refined axes based on flat grid findings. Four axes: `ma_period` in [100, 115,
125]; `use_rsi_filter` in [true, false]; `adx_filter` fixed at false (1 value);
`stop_rules.method` in [pullback_low, atr_multiple]; `exit_rules.primary_target_r` in
[2.5, 3.0]. This produces 24 combos (3 x 2 x 1 x 2 x 2 = 24, not 48 as the file comment
states — the comment includes adx_filter as 2 values but it is fixed at false). The focus
grid confirmed the flat grid winner and identified the m003 parameter set.

### RF Spike

The Random Forest importance spike (`spikes/regime_param_sensitivity.py` per design/18)
was run after regime-sliced grid sweeps across four windows: bear (2022), recovery (2023),
bull (2024), and full period. A `RandomForestRegressor` was fit with parameter values as
features and `expectancy_r` as the target, producing feature importances per regime window
and as a cross-regime mean.

**Importance ranking (cross-regime mean):**
```
Rank  Parameter         Mean importance  Note
#1    ma_period         0.242            Higher in bull (0.229) than bear (0.106)
#2    target_r          0.178            Higher in bull than bear
#3    use_dual_ma       0.161            Not used in m003 (eliminates trades)
#4    use_adx_filter    0.148            Consistently negative when enabled
#5    stop_method       0.145            Higher in bear (0.184) than bull (0.098)
```

The RF ranking provided the starting prioritisation for hypothesis formation.
Caveats: RF importance = variance explained in IS sample only; importance rank does not
give direction; parameters with narrow grid ranges have underestimated importance; this
is IS analysis only, OOS gate remains the promotion gate.

### Hypotheses

Eight hypotheses (plus two sub-variants) were tested against m003:

| ID    | Change                          | Outcome  | Note                              |
|-------|--------------------------------|----------|-----------------------------------|
| h01   | ma_period: 100 -> 75           | RETIRED  | IS negative, OOS weaker           |
| h01_2 | ma_period: 100 -> 120          | RETIRED  | OOS 2025 worse than m003          |
| h02   | use_dual_ma: false -> true     | RETIRED  | Zero trades in both IS and OOS    |
| h03   | stop: pullback_low -> atr 1.2x | RETIRED  | OOS 2025 still negative (pt OOS)  |
| h04   | target_r: 3.0 -> 2.5          | RETIRED  | OOS 2025 still negative (pt OOS)  |
| h05   | use_regime_filter -> true      | RETIRED  | Parameter was inert (wrong model) |
| h06   | atr_stop + 2.5R target         | RETIRED  | OOS 2024 weaker (1.981R vs 2.591) |
| h07a  | strategy regime gate (hook)    | RETIRED  | Wrong model per design/12         |
| h07b  | 4-stage SPY 50/200MA gate      | RETIRED  | Wrong model per design/12         |
| h08   | CHOPPY_BULL risk engine        | PASSED   | OOS 2024: +2.657R, 2025: +0.508R  |

h03-h05 were retired based on point OOS backtests (pre-WF-mandatory rule).
From h06 onward, walk-forward was required before retirement.

### Risk Engine

The risk engine applies a three-layer composition to determine final position size and
whether a new entry is permitted:

**Layer 1: R percent** — 1% of portfolio equity per trade (D-020). Base R in dollars =
`equity * 0.01`.

**Layer 2: Risk ladder** — A four-state machine that reduces R and heat cap as drawdown or
loss streaks accumulate (D-039). Transitions are one-way down (fast), one-way up (slow).
No state can be skipped. See Section 5 for the composition diagram.

**Layer 3: Regime modifier** — A multiplicative scale applied after the ladder (D-033).
Regime is detected daily from SPY 200MA slope and VIX percentile. Scales R and heat cap
down in non-bull conditions, but never blocks entries entirely.

The risk engine also enforces cluster limits: max 3 positions per strategy, max 3 per
sector, max 4 in the same direction (long/short) at the same time.

**h08 contribution:** Added CHOPPY_BULL as a new regime state — SPY above 200MA but VIX
above 50th percentile of trailing 252-day window. CHOPPY_BULL applies r_scale=0.5,
heat_cap_scale=0.5, max_new_entries=3. No change to strategy config or entry logic.

### Backtest

A single backtest run (`cli/backtest.py`) processes one named model config over a specified
date range and universe. The engine runs event-driven: for each trading day, it checks
exits on open positions, fills any pending orders, generates signals from the strategy,
passes signals through the risk engine, and records portfolio snapshots.

**Artifacts produced per run:**
- `manifest.yaml` — full run specification (model config snapshot, risk config snapshot,
  overlays, date range, universe, results summary)
- Trade journal CSV — all trades with entry/exit dates, prices, R outcomes
- Portfolio equity curve CSV
- Performance report (metrics: expectancy, win rate, profit factor, max drawdown, MAR, Sharpe)
- Charts (equity curve, drawdown chart, R distribution)

The manifest captures the complete runtime specification so any run can be reproduced
exactly from the manifest alone (D-044).

### Walk-Forward

Walk-forward validation (`cli/walk_forward.py`) runs rolling IS/OOS window pairs across a
longer date range. Parameters: `--is-months`, `--oos-months`, `--step-months`. The engine
generates window boundaries, runs a full backtest for each window (IS and OOS separately),
and reports OOS expectancy_r per window.

**Key configurations used in m003 cycle:**

WF-1 (primary OOS gate for first hypothesis batch):
```
IS: 2021-01-01 to 2023-12-31  (36 months)
OOS: 2024-01-01 to 2024-12-31 (12 months)
```

WF-C (current-regime test for 2025 weakness):
```
IS: 2023-01-01 to 2024-12-31  (24 months)
OOS: 2025-01-01 to 2025-present
```

Extended WF (full-cycle structure test):
```
IS: 36 months, OOS: 12 months, step: 12 months
Range: 2015-01-01 to 2026-02-28
9 windows generated
```

The OOS gate for hypothesis promotion requires E(R) > 0 across multiple OOS windows
(not just one). A hypothesis is not retired based on point OOS backtests alone — walk-forward
is mandatory (established as a firm rule from h06 onward; h03-h05 are grandfathered exceptions
marked `validation_method: point_oos` in the registry).

### Model Registry

The model registry (`config/strategies/pullback/model-registry.yaml`) is the single source
of truth for what has been tested and what the outcome was. It is human-maintained — CLI
runs never write to it. Four tiers:

**active** — The current production candidate(s). Normally one per strategy. Currently:
`pullback_m003`.

**reference** — Validated models kept as historical baselines. Not traded. Currently:
`pullback_m001`, `pullback_m002`. Never deleted.

**hypothesis** — Controlled experiments in progress or completed but not yet retired.
Each entry carries: parent model ID, hypothesis sentence, exact param_change delta,
RF importance rank, status, and OOS expectancy_r. CLI never writes here. Currently:
`pullback_m003_h05`, `pullback_m003_h07a`, `pullback_m003_h07b`, `pullback_m003_h08`.

Note: h05, h07a, and h07b remain in the hypothesis tier (not retired) because they
are annotated as `wrong_model: true` — structural misclassifications, not experiments that
simply failed OOS. h08 is marked `status: passed`.

**retired** — Hypothesis entries that failed the OOS gate. Kept for institutional memory.
Currently: h01, h01_2, h02, h03, h04, h06.

---

## 3. Model Lifecycle Diagram

```
                        pullback_m001
                        (reference — pure price action baseline)
                              |
                              | adds: dual MA + ADX + RSI + ATR stop
                              v
                        pullback_m002
                        (reference — more filters, not grid-optimised)
                              |
                              | flatgrid (144 combos) + focusgrid (24 combos)
                              | IS 2021-2023
                              | Winner: ma=100, rsi=true, pullback_low, 3R target
                              v
                        pullback_m003  <-- ACTIVE (2026-03-04)
                        OOS 2024: +2.591R
                        OOS 2025: -0.109R (weak)
                              |
              ________________|_____________________
              |        |       |       |            |
              v        v       v       v            v
            h01      h01_2   h02     h03          h04
          ma=75    ma=120  dual_ma  atr_stop    target=2.5R
          RETIRED  RETIRED RETIRED  RETIRED       RETIRED
          (IS neg) (2025   (zero    (2025 still   (2025 still
                   worse)   trades)  negative,    negative,
                                    pt OOS)       pt OOS)
              |
              | [architecture error discovered: use_regime_filter inert]
              |
              v
            h05 — use_regime_filter=true
            RETIRED — wrong_model: true
            (parameter never read; entry gate = wrong model)
              |
              | [WF-mandatory rule established]
              |
              v
            h06 — atr_stop + 2.5R target  (combined h03+h04)
            WF-1 OOS 2024: +1.981R  (weaker than m003)
            WF-C OOS 2025: +0.095R  (marginally positive)
            RETIRED — 2024 performance traded off for 2025 fix
              |
              | [design/12 principle formalised: entry gates = wrong model]
              |
              v
            h07a — strategy-level regime gate (set_regime hook)
            WF-C OOS 2025: -0.161R  (worse than m003)
            RETIRED — wrong_model: true
              |
              v
            h07b — 4-stage SPY 50/200MA gate
            WF-C OOS 2025: -0.153R
            RETIRED — wrong_model: true
            (SPY 50MA only crossed 200MA in June 2025 -- after weakness)
              |
              | [correct model: risk engine only, no entry gate]
              |
              v
            h08 — CHOPPY_BULL regime (risk engine only)
            r_scale=0.5, heat_cap_scale=0.5, max_new_entries=3
            when VIX > 50th pct trailing 252d AND SPY > 200MA
            WF-1 OOS 2024: +2.657R
            WF-C OOS 2025: +0.508R  (flips positive from -0.109R)
            PASSED OOS GATE
            (No strategy config change. m003 YAML unchanged.)
              |
              v
            [h08 implemented in risk.yaml as choppy_bull regime]
            [m003 remains active; h08 is a risk engine enhancement]
            [no new model promoted — h08 is not a strategy change]

  *** NOTE: h08 does not produce a new model (m004). It patches the risk
      engine that m003 runs on. The question of whether to promote it
      as m004 is an open decision. ***
```

---

## 4. Hypothesis Testing Workflow

Step-by-step process for a single hypothesis.

```
+------------------------------------------------------------------+
| STEP 1: FORMATION                                                |
|                                                                  |
|  Input: RF importance ranking + known failure modes              |
|  Action: Write one-sentence hypothesis                           |
|  Format: "Changing [param] from [X] to [Y] will improve         |
|           [failure mode] because [mechanism]."                   |
|  Rule: One change per hypothesis. Two independent justifications |
|        required: RF rank AND first-principles intuition.         |
|  Output: Written hypothesis filed in decisions log or Q-file     |
|  Gate: Do not proceed until hypothesis is written.               |
+------------------------------------------------------------------+
         |
         v
+------------------------------------------------------------------+
| STEP 2: REGISTRY ENTRY                                           |
|                                                                  |
|  Action: Manually add entry to model-registry.yaml              |
|          under the hypothesis: tier                              |
|  Fields: parent, hypothesis, param_change, rf_importance,        |
|          status: in_progress                                     |
|  Rule: CLI never writes registry. Human-only.                    |
|  Output: Registry entry created before any run starts           |
+------------------------------------------------------------------+
         |
         v
+------------------------------------------------------------------+
| STEP 3: CONFIG CREATION                                          |
|                                                                  |
|  Action: Write hypothesis YAML config (or patch risk.yaml        |
|          for risk-engine hypotheses like h08)                    |
|  Naming: {parent_model_id}_h{sequence}.yaml                      |
|  Rule: Config carries exact delta from parent.                   |
|        All other params are inherited from parent.               |
|  Output: e.g. pullback_m003_h06.yaml                             |
+------------------------------------------------------------------+
         |
         v
+------------------------------------------------------------------+
| STEP 4: IS BACKTEST (optional pre-screen)                        |
|                                                                  |
|  Command: cli/backtest.py --strategy m003_hXX                    |
|           --start 2021-01-01 --end 2023-12-31                    |
|  Purpose: Cheap IS sanity check (zero trades = retire now)       |
|  Outputs: manifest.yaml, trades CSV, equity curve, report        |
|  Rule: IS pass does NOT constitute promotion gate.               |
|        Only OOS (WF) results count.                              |
+------------------------------------------------------------------+
         |
         v
+------------------------------------------------------------------+
| STEP 5: WALK-FORWARD                                             |
|                                                                  |
|  Command: cli/walk_forward.py --strategy m003_hXX               |
|           --is-months 36 --oos-months 12 --step-months 12        |
|  Required from h06 onward. Mandatory before retirement.          |
|                                                                  |
|  Minimum: Run WF-1 (IS=2021-23, OOS=2024) AND WF-C (OOS=2025)   |
|  Extended: Run 9-window WF (2015-2026) for structural view       |
|                                                                  |
|  Outputs: Per-window OOS expectancy_r, manifest.yaml            |
+------------------------------------------------------------------+
         |
         v
+------------------------------------------------------------------+
| STEP 6: OOS GATE CHECK                                           |
|                                                                  |
|  Promotion criteria (ALL must hold):                             |
|    a. OOS E(R) > 0 across multiple WF windows (not just one)     |
|    b. Does not significantly degrade performance where m003 works |
|    c. Risk ladder behaviour acceptable (not constantly defensive) |
|                                                                  |
|  Failure criteria:                                               |
|    OOS E(R) < 0 in any primary window, OR                        |
|    OOS E(R) significantly weaker than parent in key windows       |
|                                                                  |
|  Do NOT iterate OOS to make it pass — that is OOS overfitting.   |
+------------------------------------------------------------------+
         |
         +---------+-----------+
         |                     |
         v                     v
+------------------+   +----------------------+
| GATE PASSES      |   | GATE FAILS           |
|                  |   |                      |
| Update registry: |   | Update registry:     |
|   status: passed |   |   status: failed     |
|   oos results    |   |   failure_reason     |
| Promote as next  |   | Move to retired tier |
| sequential model |   | Document failure mode|
| (e.g. m004)      |   | Return to Step 1     |
| active tier      |   | with updated priors  |
+------------------+   +----------------------+
```

---

## 5. Risk Engine Composition Diagram

How position size is calculated from base R to final size.

```
INPUTS
  portfolio_equity = $10,000
  r_percent = 0.01  (1%)
  entry_price = $150.00
  stop_price =  $145.00  (risk per share = $5.00)

STEP 1: BASE R IN DOLLARS
  base_R_dollars = portfolio_equity * r_percent
  base_R_dollars = $10,000 * 0.01 = $100

STEP 2: RISK LADDER — r_scale based on DD + loss streak state
  +----------+---------------+-------------+------+------------+
  | State    | DD threshold  | Loss streak | Rscl | Heat cap   |
  +----------+---------------+-------------+------+------------+
  | normal   | < 8%          | < 6         | 1.00 | 5.0R       |
  | caution  | 8-14%         | 6-7         | 0.75 | 4.0R       |
  | defensive| 14-20%        | 8-9         | 0.50 | 3.0R       |
  | kill_swt | >= 20%        | >= 10       | 0.00 | no entries |
  +----------+---------------+-------------+------+------------+
  Transitions: DD threshold OR loss streak (whichever triggers first)
  Recovery: kill_switch -> 10-day pause -> defensive; caution->normal requires DD < 5%

  Example (normal state):
  ladder_r_scale = 1.0
  ladder_heat_cap = 5.0R

STEP 3: REGIME MODIFIER — multiplicative after ladder
  +-------------+------------------------------+-------+---------------+---------------+
  | State       | Detection                    | Rscl  | Heat cap scl  | Max entries   |
  +-------------+------------------------------+-------+---------------+---------------+
  | bull        | SPY > 200MA, slope positive  | 1.0   | 1.0           | (unlimited)   |
  | choppy_bull | SPY > 200MA, VIX > 50th pct  | 0.5   | 0.5           | 3             |
  | weak_bull   | SPY > 200MA, 50MA < 200MA    | 0.5   | 0.5           | 2 (exp.)      |
  | neutral     | SPY near 200MA               | 0.5   | 0.5           | 2             |
  | bear        | SPY < 200MA, slope negative  | 0.25  | 0.25          | 1             |
  +-------------+------------------------------+-------+---------------+---------------+
  Note: regime modifier is multiplicative, not additive.
  Fallback: if SPY data absent, defaults to bull scaling silently.

  Example (bull regime):
  regime_r_scale = 1.0
  regime_heat_cap_scale = 1.0

STEP 4: COMPOSED R
  composed_R = base_R_dollars * ladder_r_scale * regime_r_scale
  composed_R = $100 * 1.0 * 1.0 = $100  (in normal/bull)

  In choppy_bull regime (normal ladder state):
  composed_R = $100 * 1.0 * 0.5 = $50

  In defensive ladder + choppy_bull regime:
  composed_R = $100 * 0.5 * 0.5 = $25

STEP 5: POSITION SIZE
  shares = composed_R / risk_per_share
  shares = $100 / $5.00 = 20 shares

  Position dollar value = 20 * $150.00 = $3,000
  As % of equity: $3,000 / $10,000 = 30%

STEP 6: HEAT CAP CHECK
  composed_heat_cap = ladder_heat_cap * regime_heat_cap_scale
  In normal/bull: 5.0R * 1.0 = 5.0R total open risk permitted

  current_open_risk_R = sum of (entry - stop) * shares / base_R for all positions

  If current_open_risk_R + 1.0R > composed_heat_cap:
    => BLOCKED. New entry not permitted.

  VIX-based volatility adjustment (config/risk.yaml):
    If VIX > 80th percentile of trailing window:
      heat_cap -= 1.0R (additional reduction on top of regime scaling)

CLUSTER LIMITS (additional gates):
  max_per_strategy: 3  (max 3 open positions in same strategy)
  max_per_sector:   3  (max 3 open positions in same sector)
  max_same_dir:     4  (max 4 long positions at once)
  All checked independently before any new entry is approved.

APPROVAL DECISION
  If all gates pass -> position size returned -> order created
  If any gate fails -> signal rejected
```

---

## 6. Walk-Forward Window Structure

How the 9-window extended WF (IS=36mo, OOS=12mo, step=12mo) was structured.

```
2015   2016   2017   2018   2019   2020   2021   2022   2023   2024   2025   2026
 |      |      |      |      |      |      |      |      |      |      |      |

Window 1:
[======== IS (36mo) ========][= OOS (12mo) =]
 Jan15                        Jan18           Dec18
                              ^
                              OOS result: +0.199R (volatile/correction)

Window 2:                 (step 12mo forward)
       [======== IS (36mo) ========][= OOS (12mo) =]
        Jan16                        Jan19           Dec19
                                     ^
                                     OOS result: +0.248R (bull)

Window 3:
              [======== IS (36mo) ========][= OOS (12mo) =]
               Jan17                        Jan20           Dec20
                                            ^
                                            OOS result: -0.538R (COVID crash) FAIL

Window 4:
                     [======== IS (36mo) ========][= OOS (12mo) =]
                      Jan18                        Jan21           Dec21
                                                   ^
                                                   OOS result: +0.337R (bull)

Window 5:
                            [======== IS (36mo) ========][= OOS (12mo) =]
                             Jan19                        Jan22           Dec22
                                                          ^
                                                          OOS result: -0.909R (bear) FAIL

Window 6:
                                   [======== IS (36mo) ========][= OOS (12mo) =]
                                    Jan20                        Jan23           Dec23
                                                                 ^
                                                                 OOS result: -0.344R FAIL
                                                                 (unexpected: recovery/bull year)

Window 7:
                                          [======== IS (36mo) ========][= OOS (12mo) =]
                                           Jan21                        Jan24           Dec24
                                                                         ^
                                                                         OOS result: +2.657R (strong bull)

Window 8:
                                                 [======== IS (36mo) ========][= OOS (12mo) =]
                                                  Jan22                        Jan25           Dec25
                                                                               ^
                                                                               OOS result: +0.394R (choppy bull)

Window 9:
                                                        [======== IS (36mo) ========][= OOS (12mo) =]
                                                         Jan23                        Jan26  Feb26
                                                                                      ^
                                                                                      OOS result: +0.316R (partial)

SUMMARY:
  Total windows: 9
  OOS positive:  6 (W1, W2, W4, W7, W8, W9)
  OOS negative:  3 (W3 COVID, W5 bear 2022, W6 unexpected 2023 failure)
  Avg OOS E(R):  +0.262R
  Pattern: strategy works in bull regimes; structural failure in bear + crash

IMPORTANT NOTE on IS/OOS framing:
  Because m003 parameters are FIXED (not being optimised per IS window),
  the IS windows here do not represent training. All windows use the same
  parameter set. This is effectively SEQUENTIAL REGIME TESTING, not
  training + generalisation validation. The IS/OOS distinction is only
  meaningful when parameters are being fit to IS data.
```

---

## 7. How Everything Connects

Component relationship map for the full m003 pipeline.

```
+------------------+      +-----------------+
|  yfinance API    |----->|  DataStore      |
+------------------+      | (Parquet+SQLite)|
                          +-----------------+
                                 |
                                 v
                          +-----------------+
                          |  DataService    |<-------+
                          | (serves OHLCV)  |        |
                          +-----------------+        |
                                 |                   |
       +--------------------------+                   |
       |                          |                   |
       v                          v                   |
+------------+            +-----------------+         |
| Universe   |            |  BacktestEngine |         |
| Builder    |            |  (event-driven) |         |
|            |            |                 |         |
| liquid_    |--symbols-->|  daily loop:    |         |
| sp500      |            |  1. check exits |         |
|            |            |  2. fill orders |         |
| ethical    |            |  3. gen signals |         |
| denylist   |            |  4. risk eval   |         |
| restricted |            |  5. snapshots   |         |
+------------+            +--------+--------+         |
                                   |                  |
           +---------------+-------+------+           |
           |               |              |           |
           v               v              v           |
   +--------------+  +-----------+  +-----------+    |
   | PullbackStgy |  | RiskEngine|  | Analytics |    |
   |              |  |           |  |           |    |
   | reads:       |  | reads:    |  | manifest  |    |
   | ModelConfig  |  | RiskConfig|  | charts    |    |
   | (pullback_   |  | (risk.yaml|  | reports   |    |
   |  m003 YAML)  |  |           |  |           |    |
   |              |  | ladder    |  +-----------+    |
   | signals ->   |  | regime    |                   |
   | (no regime   |  | heat cap  |                   |
   |  gating)     |  | clusters  |                   |
   +--------------+  +-----------+                   |
           |                |                         |
           |                +------- SPY data --------+
           |                         (for regime det.)
           |
    +------+------+
    |  Overlays   |
    | (optional)  |
    | filter,     |
    | bracket,    |
    | risk,       |
    | sizing      |
    | (future)    |
    +-------------+

MODEL REGISTRY (human-maintained, never written by CLI):
+----------------------------------------------------------+
| config/strategies/pullback/model-registry.yaml          |
|                                                          |
| active:                                                  |
|   pullback_m003  [promoted 2026-03-04]                   |
| reference:                                               |
|   pullback_m001, pullback_m002                           |
| hypothesis:                                              |
|   h05 (wrong_model), h07a (wrong_model)                 |
|   h07b (wrong_model), h08 (passed)                      |
| retired:                                                 |
|   h01, h01_2, h02, h03, h04, h06                        |
+----------------------------------------------------------+

MANIFEST (machine-written per run by CLI, read-only):
+----------------------------------------------------------+
| output/{run_type}/{strategy}/{timestamp}/manifest.yaml  |
|                                                          |
| Fields: run_id, run_type, timestamp, status,            |
|   model_config (full snapshot), risk_config (full snap) |
|   overlays, run_params, results                          |
|                                                          |
| Written: in_progress at run start                        |
| Updated: completed/failed at run end                     |
+----------------------------------------------------------+

GRID CONFIG (lab-only experiment design, never a named model):
+----------------------------------------------------------+
| config/strategies/pullback/pullback_flatgrid.yaml  144c  |
| config/strategies/pullback/pullback_focusgrid.yaml  24c  |
|                                                          |
| Results: output/grid/{run_id}/ (not committed)           |
| Config: committed (documents experiment design)          |
+----------------------------------------------------------+
```

---

## 8. Process Workflow Template

Reusable checklist for future model development cycles.
Apply starting from m004. Each phase has clear inputs, steps, outputs, and exit criteria.

---

### Phase 0: Baseline (Stress Test Current Active Model)

**Inputs:**
- Active model config (e.g. pullback_m003.yaml)
- model-registry.yaml entry for the active model

**Steps:**
1. Run backtest across multiple date windows covering different regimes:
   - Bear window (e.g. 2022)
   - Recovery window (e.g. 2023)
   - Bull window (e.g. 2024)
   - Full available history (e.g. 2015-2026)
2. Run WF with extended window set (IS=36mo, OOS=12mo, step=12mo)
3. Review per-regime OOS expectancy in the WF table
4. Categorise failure modes: regime-specific? parameter-driven? structural?
5. Document failure modes explicitly before any hypothesis formation

**Outputs:**
- Failure mode document (minimum: a section in a checkpoint or question file)
- Per-regime performance table
- Identified weakest regime window(s)

**Exit criteria:**
- At least one clearly identified failure mode with a mechanism hypothesis
- Do not proceed to Phase 1 without a documented target for improvement

**Rules:**
- No hypothesis formation in this phase. Observation only.
- "It is weak in choppy periods" is not a failure mode. "In choppy periods,
  the 3R target is rarely reached because price reverses before completion"
  is a failure mode.

---

### Phase 1: RF Parameter Importance Spike

**Inputs:**
- Failure modes from Phase 0
- Existing flatgrid results (if available) OR run a new regime-sliced grid sweep

**Steps:**
1. If no regime-sliced grid results exist: run flatgrid across regime windows
   (bear / recovery / bull / full period separately)
2. Build results matrix: combo x regime -> expectancy_r
3. Fit RandomForestRegressor: features = parameter values, target = expectancy_r
4. Extract feature importances per regime window and cross-regime mean
5. Validate: does the importance ranking agree with first-principles intuition?
   - If yes: use as primary input to Phase 2
   - If no: treat as one signal among several; investigate discrepancies

**Outputs:**
- Ranked parameter list with cross-regime importance scores
- Regime-specific importance breakdown (identifies regime-sensitive parameters)

**Exit criteria:**
- Importance ranking produces an output that either (a) agrees with intuition,
  or (b) reveals a clear discrepancy worth investigating
- If ranking is entirely random or produces nonsense: document and skip RF;
  rely on first-principles for Phase 2

**Rules:**
- RF importance = IS variance explained. It is a hypothesis-generation input,
  not a mechanical selection rule.
- RF importance does not give direction (increase or decrease a parameter).
- This phase produces a priority list, not a conclusion.

---

### Phase 2: Hypothesis Formation

**Inputs:**
- RF importance ranking from Phase 1
- Documented failure modes from Phase 0
- First-principles intuition about strategy mechanics

**Steps:**
1. For each candidate parameter (top-ranked with intuitive backing):
   a. Write hypothesis sentence: "Changing [param] from [X] to [Y] will
      improve [failure mode] because [mechanism]."
   b. Verify two independent inputs: RF rank + first-principles.
      If only one input justifies it: flag for discussion, do not proceed.
   c. Identify direction and candidate value range
2. Order candidates by priority (highest RF rank + clearest mechanism first)
3. Start with the single highest-confidence candidate. Do not batch multiple.

**Outputs:**
- Written hypothesis (minimum: one sentence in decisions log or Q-file)
- Registry entry created under hypothesis tier before any run starts
- Named hypothesis config YAML written or risk.yaml patch identified

**Exit criteria:**
- Hypothesis passes the two-input test (RF + intuition)
- Registry entry exists
- Config delta is exactly one change from parent

**Rules:**
- One change per hypothesis. If you cannot attribute an outcome to a single
  change, the test is ambiguous.
- Entry gates are the wrong model (design/12). Hypotheses that block strategy
  entries based on regime are rejected before testing.
- Risk engine changes (regime r_scale adjustments) are valid hypotheses.
- "Tune parameter X because it ranked #1" is not a hypothesis. State the
  mechanism and the failure mode being addressed.

---

### Phase 3: Hypothesis Validation

**Inputs:**
- Hypothesis config YAML (or risk.yaml patch)
- Model registry entry (status: in_progress)
- WF window plan (at minimum: WF-1 and WF-C)

**Steps:**
1. Optional IS pre-screen: run backtest on IS window
   - If zero trades: retire immediately, no WF needed
   - If trades exist: proceed to WF
2. Run WF-1 (primary OOS gate window)
3. Run WF-C (current regime window — most recent data)
4. If both WF windows positive: run extended WF (9-window) for structural view
5. Compare against parent model in each OOS window
6. Record OOS expectancy_r in registry entry

**Outputs:**
- WF results per window (OOS expectancy_r)
- Manifests for all runs
- Registry updated with oos results and status

**Exit criteria for promotion:**
- OOS E(R) > 0 in both WF-1 and WF-C
- Does not significantly degrade OOS performance in windows where parent works
- Risk ladder state during OOS windows is acceptable (not stuck in defensive)

**Exit criteria for retirement:**
- OOS E(R) < 0 in any primary window, OR
- OOS weaker than parent in primary windows without compensating improvement elsewhere

**Rules:**
- Walk-forward is mandatory. Point OOS backtests (fixed windows) are a pre-screen
  only, not a retirement or promotion gate.
- Do NOT re-run OOS with tweaked parameters to chase a passing result.
  If the hypothesis fails, document it and return to Phase 2.
- IS performance is not a gate. A hypothesis can pass IS and fail OOS —
  that is the normal finding and is informative.

---

### Phase 4: Promotion Decision

**Inputs:**
- WF results from Phase 3
- Comparison against parent model across all tested windows
- Registry entry status (passed / failed)

**Steps (if OOS gate passes):**
1. Assign next sequential model ID (e.g. m004)
2. Write promoted model YAML config to
   `config/strategies/pullback/pullback_m004.yaml`
3. Add active tier entry to model-registry.yaml
4. Move or archive hypothesis config YAMLs
5. Mark hypothesis tier entry as promoted or remove it

**Steps (if OOS gate fails):**
1. Update registry entry: status: failed, failure_reason documented
2. Move entry from hypothesis tier to retired tier
3. Write failure mode analysis: what was predicted, what happened, mechanism
4. Consider: does the failure narrow or expand the hypothesis search space?

**Outputs (pass):**
- New promoted model YAML
- Registry active tier entry
- Hypothesis entry retired or removed

**Outputs (fail):**
- Registry retired tier entry with failure_reason
- Failure mode analysis in checkpoint or design note

**Rules:**
- A hypothesis that passes the OOS gate is promoted as the next model.
  It replaces the active model. The prior active model moves to reference.
- A hypothesis that modifies the risk engine only (e.g. h08) may be
  implemented as a risk config change without producing a new model ID.
  Document this edge case explicitly in the registry and checkpoint.
- Never delete retired entries. Negative results are institutional memory.

---

### Phase 5: Registry and Documentation

**Inputs:**
- Model-registry.yaml (updated through Phase 4)
- Manifests from all runs
- Checkpoint from current session

**Steps:**
1. Review model-registry.yaml for completeness:
   - All hypothesis entries have OOS results filled in
   - All retired entries have failure_reason
   - Active model entry has promoted_date and oos_expectancy_r
2. Write session checkpoint (checkpoints/YYYY-MM-DD-HHMMSS.md)
3. Update 00-project-overview.md with latest checkpoint pointer
4. Log any new decisions to 01-decisions-log.md
5. Flag open questions: what did this cycle reveal that requires investigation?

**Outputs:**
- Complete registry (no entries with status: in_progress)
- Session checkpoint
- Updated project overview
- Any new design notes or Q-files for open questions

**Rules:**
- The registry is the single source of truth. If the checkpoint and the
  registry disagree, the registry wins.
- Open questions raised during this cycle belong in the next cycle's Phase 0.
- Do not begin Phase 0 of the next cycle without a checkpoint from this one.

---

## 9. Key Decisions Reference

Decisions from `01-decisions-log.md` that directly shaped the m003 process.

| D#   | Decision                                     | m003 Relevance                              |
|------|----------------------------------------------|---------------------------------------------|
| D-007| R-based sizing: 1%, 5R heat cap, DD throttle | Foundation of all position sizing in m003   |
| D-033| Regime is a risk modifier, not a gate        | Invalidated h05, h07a, h07b; enabled h08    |
| D-034| Three-layer config: named / overlays / grid  | Flatgrid + focusgrid architecture           |
| D-039| Four-state risk ladder (normal/caution/def/KS)| Ladder composes with regime modifier        |
| D-040| Zone/Stage/Model vocabulary                  | m001, m002, m003 naming convention          |
| D-041| Flatgrid + Bayesian in parallel (design)     | Flatgrid phase executed; Bayesian deferred  |
| D-043| Strategy / Model / Setup hierarchy           | Backtest attributes results to a model      |
| D-044| Run manifests — pipeline reproducibility     | Every CLI run produces manifest.yaml        |
| D-045| Per-strategy model registry location         | Registry lives next to strategy YAML files  |
| D-047| Regime-aware RF spike (hypothesis input)     | RF importance ranking drove h01-h04 order   |
| D-048| Tiered registry with hypothesis tracking     | hypothesis/retired tiers, WF-mandatory rule |
| D-049| Overlay taxonomy (filter/bracket/risk/sizing)| Defines overlay architecture for m004+      |

**Additional supporting decisions:**
| D#   | Decision                                     | Relevance                                   |
|------|----------------------------------------------|---------------------------------------------|
| D-004| Config-driven architecture                   | YAML configs for all strategy params        |
| D-005| Event-driven backtest engine                 | Backtest loop structure                     |
| D-014| Lab validation: BT -> WF -> sensitivity      | Original validation pipeline                |
| D-015| Three tiers of changes (param/indicator/logic)| One-change-per-hypothesis rule              |
| D-029| Kill switch parameters for 28% WR strategy   | Kill switch thresholds in risk.yaml         |
| D-035| Overlays are strategy-agnostic               | Cross-cutting config patches                |

---

## Appendix: m003 Run Command Reference

Documented for reproducibility. Key commands used in the m003 cycle.

**Grid sweep (IS 2021-2023, full universe):**
```
PYTHONPATH=src python cli/grid_runner.py \
  --grid config/strategies/pullback/pullback_flatgrid.yaml \
  --universe liquid_sp500 \
  --start-date 2021-01-01 --end-date 2023-12-31
```

**Single backtest (OOS 2024):**
```
PYTHONPATH=src python cli/backtest.py \
  --strategy pullback_m003 \
  --universe liquid_sp500 \
  --start-date 2024-01-01 --end-date 2024-12-31
```

**Walk-forward (WF-1: IS 2021-2023, OOS 2024):**
```
PYTHONPATH=src python cli/walk_forward.py \
  --strategy pullback_m003 \
  --universe liquid_sp500 \
  --start-date 2021-01-01 --end-date 2024-12-31 \
  --is-months 36 --oos-months 12 --step-months 12
```

**Extended walk-forward (9 windows, 2015-2026):**
```
PYTHONPATH=src python cli/walk_forward.py \
  --strategy pullback_m003 \
  --universe liquid_sp500 \
  --start-date 2015-01-01 --end-date 2026-02-28 \
  --is-months 36 --oos-months 12 --step-months 12
```

**Full 10-year backtest:**
```
PYTHONPATH=src python cli/backtest.py \
  --strategy pullback_m003 \
  --universe liquid_sp500 \
  --start-date 2015-01-01 --end-date 2026-02-28
```

---

## 10. Critic's Review — Gaps, Issues, and Process Failures

**Written:** 2026-03-06
**Scope:** The complete m003 hypothesis testing cycle, from grid sweep through h08 OOS gate passage.
**Standard applied:** What a rigorous systematic trader would require before trusting these results with capital.

This section is intentionally harsh. The purpose is not to invalidate the work done but to surface the
assumptions that have not been stress-tested and the procedural gaps that could invalidate the
conclusions if left unaddressed.

---

### A. Data and Universe Integrity

**A1. Survivorship bias — liquid_sp500 is a 2025 snapshot applied to a 2015 backtest.**

Issue: The universe filter produces ~466 symbols based on current S&P 500 constituents and current
liquidity characteristics. When this list is applied to backtests starting in 2015, it contains only
companies that survived to 2025 — companies that were added to the S&P 500 after 2015 are included
in the 2015 data, and companies that were removed (due to distress, acquisition, or delisting) are
excluded. The surviving pool is not the pool that was available in 2015. Pullback setups on
structurally stronger companies (those that survived eleven years) will systematically outperform
what a real 2015 trader could have achieved.

Why it matters: This is the most significant data integrity issue in the entire m003 cycle. The full
10-year backtest result ($13,439 from $10,000, +34% total) and the OOS window results are all
computed on a survivorship-biased universe. The true edge may be smaller. The 2022 and 2020 windows
were already negative — on a survivorship-biased universe. Without bias correction, we cannot know
how much worse those windows would have been on the actual 2015/2020/2022 investable universe.

Corrective action for m004: Before using WF results to inform m004 design decisions, construct a
point-in-time universe for each OOS window using historical constituent data (e.g., CRSP, Sharadar,
or a manually maintained S&P 500 historical membership file). At minimum, acknowledge in every
result table that the universe is survivorship-biased and that stated results are upper bounds.

**A2. Look-ahead bias — grid IS window (2021-2023) overlaps with OOS validation windows.**

Issue: The grid sweep selected m003 parameters using IS=2021-2023. The primary OOS gate used
WF-1 (OOS=2024) and WF-C (OOS=2025). These two windows are temporally clean — 2024 and 2025 are
strictly after the IS period. However, the extended 9-window WF (2015-2026) includes windows with
OOS years 2018, 2019, 2020, 2021, 2022, 2023 — several of which overlap with or precede the IS
window used for grid selection. Calling these windows "OOS" is a misnomer. The parameters were
chosen in part because they performed well in 2021-2023, and any OOS window that covers 2021-2023
is not out-of-sample relative to the grid.

Why it matters: Windows 4 (OOS=2021) and 5 (OOS=2022) in the extended WF are not truly
out-of-sample. Window 6 (OOS=2023) ends one day before the IS training period ends — it is
effectively in-sample. Presenting these as OOS results inflates the apparent win rate (6/9 positive
windows). The true OOS record — windows that are fully outside the IS period — is just two windows:
2024 and 2025. Both happen to be positive, which is the basis for the OOS gate passage. That is
correct. But the 6/9 framing in the checkpoint is misleading and should not be used in m004 planning.

Corrective action: In all future documents and assessments, distinguish clearly between (a) the two
genuine OOS windows (2024, 2025) on which the OOS gate is based, and (b) the extended sequential
regime test (all 9 windows) which is structurally different from IS/OOS validation.

**A3. yfinance data quality — no version control on the underlying data.**

Issue: yfinance provides adjusted OHLCV data retroactively modified for splits and dividends. When
a split or restatement occurs, historical prices change. There is no record of which version of
yfinance data was used for each grid run or each WF window. If data is refreshed between the grid
sweep and the OOS validation, the IS grid results and the OOS results are computed on different
underlying data. The decisions log (D-017) acknowledges this risk and defers implementation.

Why it matters: Decisions about which parameters to promote were based on specific grid results.
If the data underlying those results has since been revised by yfinance (e.g., due to a retroactive
split adjustment on a high-weight symbol), the grid ranking may have changed. This cannot be
audited post-hoc without data versioning.

Corrective action for m004: Before beginning the next grid sweep, snapshot the data with a hash or
timestamp. Record the data version alongside every run result in the manifest. The manifest
infrastructure is already in place — extend it to capture a data fingerprint (e.g., date range of
last yfinance pull per symbol).

---

### B. Statistical Validity

**B1. The OOS gate sample sizes are too small to be statistically reliable.**

Issue: The primary OOS gate is based on two walk-forward windows: WF-1 (OOS=2024, reported as
2.591R) and WF-C (OOS=2025, reported as +0.508R for h08). The checkpoint records trade counts for
individual hypotheses ranging from 13 to 35 trades in OOS windows. With 13-35 trades and a 29.2%
win rate, the confidence interval on expectancy is wide enough to include zero. At 30 trades with a
mean of 0.5R and typical pullback trade variability, a 95% confidence interval spans roughly
+/-0.5R — the true expectancy could plausibly be near zero. The OOS gate declared passage on the
basis of point estimates, not distributional assessments.

Why it matters: Two positive OOS windows with thin trade counts is the minimum possible evidence
of an edge, not strong evidence. The decision to call h08 "passed" and consider m003+h08 as a
candidate for paper trading rests on a sample that would not pass basic statistical scrutiny.

Corrective action: For m004, define a minimum trade count threshold as a formal component of the
OOS gate criteria (e.g., minimum 50 trades across the two OOS windows combined). Add a confidence
interval calculation to the WF CLI output. A hypothesis that passes on 20 trades should require a
different label than one that passes on 100 trades.

**B2. IS/OOS framing is structurally misleading when nothing is being fitted on IS.**

Issue: The checkpoint itself acknowledges this: "IS/OOS distinction not meaningful here — m003
parameters are fixed, nothing is being fit. This is effectively sequential regime testing, not
training+generalization validation." This is correct and commendably honest. However, the registry
still uses `wf1_oos_2024_expectancy_r` and `wfc_oos_2025_expectancy_r` as field names, and the
process documentation continues to describe these runs as "walk-forward." The terminology implies a
generalization test that is not occurring.

Why it matters: Future readers of the registry — including a future version of this project after
a multi-month gap — will interpret "WF OOS" as meaning "the model generalised from training data
to held-out data." That is not what happened. The process is closer to regime segmentation testing:
does this fixed configuration produce positive returns in these specific market environments? That
is a valid and useful test, but it is a different claim.

Corrective action: Rename the extended WF results in the registry and future documents to
`sequential_regime_test` or `fixed_param_regime_test` to distinguish them from genuine IS/OOS
validation. Reserve `wf_oos` terminology for experiments where parameters are actually being
selected on IS data.

**B3. No Monte Carlo or trade-order randomization.**

Issue: All results are reported as single-path outcomes — the sequence of trades occurred in
historical order, and the reported expectancy is a single draw from the distribution of possible
outcomes. No bootstrapping or randomization of trade order was performed to assess how much of the
reported performance depends on the specific timing of individual trades (e.g., a large win in
November 2024 that inflates the full-year OOS result).

Why it matters: A strategy with 30 OOS trades and one 5R winner has a reported expectancy that is
highly sensitive to the timing of that single trade. If that trade had arrived two months later (in
the next OOS window), the 2024 window result would be substantially lower. Monte Carlo randomization
would reveal the width of the outcome distribution and make the edge claim more or less credible.

Corrective action: Implement trade-order bootstrapping in the backtest CLI as a diagnostic option.
Report median and 5th/95th percentile expectancy across 1,000 bootstrap draws alongside the point
estimate. This is the single highest-leverage statistical improvement available.

**B4. The 2023 OOS failure (-0.344R) is unexplained and has not been investigated.**

Issue: Window 6 of the extended WF (OOS=2023) produced -0.344R. The checkpoint flags this as
"unexplained — a recovery/bull year. Warrants investigation." As of the end of the m003 cycle,
this investigation has not been completed. This is a confirmed structural failure of the strategy
in a market environment that should, by naive classification, have been favourable.

Why it matters: 2023 was broadly a bull market recovery year (S&P 500 up approximately 26%). The
strategy underperforms in a year where it should theoretically have a favourable tailwind. This
could indicate: (a) the IS window for that WF iteration was unusually unrepresentative; (b) the
kill switch fired and halted the strategy for a significant portion of the year; (c) sector
rotation in 2023 specifically disadvantaged the pullback-to-MA-100 setup; or (d) there is a
seasonality or clustering issue in entry signals. None of these hypotheses have been tested.
Promoting to paper trading without understanding the 2023 failure means carrying an unexplained
risk into forward deployment.

Corrective action: Before m004 begins, run a diagnostic backtest on the 2023 window specifically:
examine the distribution of losses, whether the kill switch activated, which sectors dominated
losses, and whether the IS window for that WF iteration happened to include the 2022 bear market
(which may have produced conservative parameter behaviour that was wrong for 2023). Log findings
in a dedicated spike.

---

### C. Process and Methodology

**C1. h08 VIX threshold (50th percentile) was chosen by design, never validated across alternatives.**

Issue: The CHOPPY_BULL regime is defined as: SPY above 200MA and VIX above the 50th percentile of
the trailing 252-day window. The 50th percentile threshold was selected as a design choice and
written directly into the implementation. No alternative thresholds (40th percentile, 60th
percentile, fixed VIX level of 18, 20, or 22) were tested. The hypothesis was framed as "does
CHOPPY_BULL sizing help?" but the definition of CHOPPY_BULL is itself a free parameter that was
never subjected to a grid search or even a sensitivity check.

Why it matters: If the 50th percentile threshold is wrong — if the effective boundary between
"normal bull" and "choppy bull" is closer to the 40th or 65th percentile — then the h08 OOS
results reflect the specific regime classification produced by this specific threshold. The
apparent improvement from h08 (flipping 2025 from -0.109R to +0.508R) could be partially an
artefact of where the threshold happens to cut the 2025 data. This is a hidden free parameter.

Corrective action: Before treating h08 as fully validated, run a sensitivity sweep over the VIX
percentile threshold (e.g., 30th, 40th, 50th, 60th, 70th) on both OOS windows and report whether
the improvement is robust across the range. Log this as h08a (sensitivity) in m004.

**C2. RF importance used to rank hypothesis priority was trained on a specific period.**

Issue: The hypothesis ordering for m003 was determined by Random Forest feature importance from
`spikes/regime_param_sensitivity.py`. The RF was trained on IS data (2021-2023). The importance
rankings — which placed ma_period (#1, 0.242), primary_target_r (#2, 0.178), use_dual_ma (#3,
0.161), adx_filter (#4, 0.159), stop_method (#5, 0.145) — were treated as stable cross-regime
guidance. h01 was tested first (highest importance). This ordering assumption has never been
validated across other regimes.

Why it matters: Feature importance from a 3-year bull-biased IS window may not reflect parameter
sensitivity in bear markets or volatile regimes. If stop_method importance is higher in bear
regimes (which there is some evidence for — h03 notes "higher in bear 0.184 than bull 0.098"),
then the testing order was suboptimal for discovering bear-regime improvements. The RF ranking
was treated as regime-neutral when it was regime-specific.

Corrective action: For m004, compute RF importance separately per regime (bull, bear, volatile)
and note where rankings diverge. Use regime-conditional importance to inform hypothesis priority
differently depending on which structural problem m004 is trying to solve.

**C3. No pre-registration of OOS gate criteria before running the experiments.**

Issue: The OOS gate rule — "both OOS windows must be positive" — was not written down before the
h08 experiment was run. The gate criteria appear to have been defined during the process rather
than before it. The checkpoint does not cite a prior decision or document where this specific gate
rule was established. This creates the possibility (even if not the reality) that the gate was
adjusted to fit the outcomes observed.

Why it matters: Pre-registration is the minimum safeguard against post-hoc rationalisation. If
the OOS gate criteria are defined after seeing partial results, the researcher can unconsciously
set the bar at a level that the preferred hypothesis clears. This is not an accusation — it is a
structural vulnerability. A skeptical reader cannot distinguish "the gate was appropriate and the
result passed" from "the gate was set knowing the result."

Corrective action: For m004, write the OOS gate criteria in the phase plan before the first
experiment begins and mark the criteria as locked. Include: minimum trade count, minimum
expectancy per window, whether MAR ratio is a gate criterion, and what constitutes "pass" vs
"conditional pass." Do not modify these criteria after the first experiment is run.

**C4. Kill switch firing in bulk during WF runs may be a multi-symbol calibration error.**

Issue: The checkpoint and extended WF results note that the kill switch (20% drawdown threshold)
activated during the 2020 and 2022 OOS windows. When running against ~466 symbols simultaneously,
correlated losses in a crash or bear environment will hit the portfolio drawdown threshold much
faster than the per-trade loss streak threshold. A portfolio of 5 concurrent positions all stopped
out on the same day in March 2020 could trigger the kill switch within a week. This is not the
same calibration scenario as a single-instrument sequential trading setup.

Why it matters: If the kill switch is firing in the first few weeks of a bear-market OOS window
and halting the strategy for the remainder of the 10-day cooldown period (and potentially cycling
through multiple kill/recover cycles), the reported OOS expectancy for that window reflects a
partially paralysed strategy. It does not reflect what the strategy would produce with the kill
switch tuned appropriately for a multi-symbol equity portfolio. The -0.909R in 2022 and -0.538R
in 2020 could be better or worse than a correctly-calibrated engine would produce.

Corrective action: Add kill switch activation logging to the WF CLI output — report how many
times the kill switch fired per OOS window and on what dates. This allows distinguishing "the
strategy lost money in this regime" from "the strategy was disabled for 60% of this OOS window."

**C5. h05 tested an inert parameter for an entire cycle before the bug was caught.**

Issue: h05 (use_regime_filter: true) produced identical results to m003 because the parameter was
never read by the strategy code. The strategy continued to take entries regardless of the flag
value. This bug was not caught until the results were inspected and found to be identical to the
parent model. An entire hypothesis cycle — including running the WF, recording results, and
updating the registry — was completed on a test of nothing.

Why it matters: This is a process control failure. There was no automated check that a parameter
change actually altered the strategy's behaviour before running the full experiment. One wasted
cycle is minor in isolation. The more serious concern is that other "inert" parameters may exist
in the codebase that would produce similar silent no-ops if tested. The h05 incident was caught
by result inspection, not by code review or unit test.

Corrective action: Before registering any hypothesis experiment, run a smoke test: execute a
single-day backtest with the parent config and the hypothesis config and verify the outputs
differ. Add a unit test that asserts each configurable parameter in the strategy YAML actually
affects execution behaviour. This is a one-time investment in test coverage that prevents
future h05-style wasted cycles.

---

### D. Risk Engine Design

**D1. Kill switch behaviour during multi-symbol WF runs distorts OOS results structurally.**

Issue: The risk ladder kill switch halts all new entries when portfolio drawdown exceeds 20%.
In a multi-symbol backtest with up to 466 symbols generating concurrent signals, a crash like
March 2020 will produce correlated losses across many open positions simultaneously. The kill
switch likely fired within days of the crash onset and then recovered (10-day cooldown) and
potentially re-fired as the bear market continued. This means the OOS windows for 2020 and 2022
reflect a series of start-stop cycles of activity, not a clean run of the strategy.

Why it matters: The reported -0.538R (2020) and -0.909R (2022) are not simply "the strategy
lost money in a bear market." They are "the strategy lost money in a bear market while also
being repeatedly shut down and restarted." These are not the same thing. The engine's behaviour
in extreme drawdown conditions has never been explicitly tested or documented — it emerges from
the interaction of the kill switch cooldown, the recovery ladder, and the timing of market moves.
This is emergent, unvalidated behaviour that directly affects OOS results.

Corrective action: Build a drawdown state log into the backtest engine — record daily: current
DD%, risk ladder state, kill switch active/inactive. Add this log as optional output for WF
runs. Use this log to separate "true strategy performance" from "performance with kill switch
interference" in analysis. Consider whether the kill switch threshold (20%) is appropriate for
a multi-symbol portfolio or whether it should be calibrated separately per instrument count.

**D2. Risk ladder recovery transitions create multiple regime cycles within a single OOS window.**

Issue: The risk ladder recovery rules are: kill_switch -> defensive when DD recovers to 14%,
defensive -> caution when DD recovers to 5%, caution -> normal when DD recovers to 5%. In a
volatile OOS window (e.g., 2022), the portfolio could enter and exit the kill switch state
multiple times as drawdown oscillates around the 20% threshold. Each re-entry adds 10 cooldown
days. Each recovery re-cycles through the ladder stages with their corresponding r_scale and
heat_cap reductions. The cumulative effect on position sizing throughout the OOS window is
complex and has never been visualised or validated.

Why it matters: The risk engine's intended behaviour is that drawdowns trigger automatic
de-risking. The actual behaviour during volatile multi-regime windows may be persistent
under-sizing (stuck in caution or defensive state) or erratic cycling. If the engine is stuck
at r_scale=0.5 for 60% of a positive OOS window, the measured expectancy is lower than the
strategy's true expectancy would be with properly calibrated risk sizing. This conflates
risk-engine calibration error with strategy quality.

Corrective action: Run a dedicated risk engine stress test: simulate a 2022-equivalent drawdown
sequence through the ladder and log every state transition. Document the number of kill switch
cycles and the time spent at each ladder level. Compare r_scale-adjusted expectancy vs
unadjusted expectancy. This is a prerequisite for meaningful interpretation of the 2022 OOS
window.

**D3. Regime detection uses SPY 200MA — confirmed too slow for bear market onset.**

Issue: The primary regime signal is SPY price relative to 200-day MA. h07b explicitly confirmed
that the SPY 50MA did not cross below the 200MA until June 2025, after January-February 2025
weakness had already materialised. The 200MA is a slower signal than the 50MA, and the 50MA
was already too slow. The CHOPPY_BULL regime (h08) uses VIX percentile as an additional signal,
which is faster, but the foundational bull/not-bull distinction still depends on the 200MA.

Why it matters: In a fast bear market onset (e.g., March 2020: market fell 35% in 23 trading
days), the 200MA will not cross for weeks or months after significant losses have already been
taken. The risk engine's first line of defence — regime-based r_scale reduction — is effectively
disabled during the most damaging phase of a bear market. By the time the 200MA signals
BEAR, most of the damage is done. The bear r_scale=0.25 and heat_cap_scale=0.25 are never
active when they would be most useful.

Corrective action for m004: Test a faster regime signal as a supplementary early-warning trigger.
Candidates: (a) SPY below its 20-day low by more than 5%, (b) VIX above absolute threshold
(e.g., VIX > 30), (c) SPY 5-day MA below 20-day MA. These can signal DEFENSIVE posture before
the 200MA crosses. Log this as a design question for m004 rather than implementing it without
validation.

**D4. CHOPPY_BULL VIX threshold hardcoded at 50th percentile — never tested at alternatives.**

Issue: This is a risk engine design concern that complements C1 above. The choppy_bull entry in
`config/risk.yaml` has r_scale=0.5 and heat_cap_scale=0.5. These scaling values were also
chosen by design rather than validated. The combination of the VIX threshold (50th percentile)
and the scaling values (0.5/0.5) creates a two-dimensional free parameter space that was never
explored. The r_scale=0.5 choice was likely imported from the neutral/weak_bull regime settings
by analogy.

Why it matters: If the appropriate scaling for choppy-bull conditions is r_scale=0.7 (less
aggressive reduction), the current configuration is leaving return on the table in moderately
elevated volatility. If it should be 0.3 (more aggressive), positions are too large. The
scaling choice directly determines OOS expectancy in the choppy_bull regime windows and was
never subjected to any form of sensitivity analysis.

Corrective action: Include a sensitivity table in the h08 assessment: report OOS expectancy for
r_scale values of 0.3, 0.5, 0.7 and heat_cap_scale values of 0.3, 0.5, 0.7 across both OOS
windows. This 9-cell grid takes one afternoon to run and materially strengthens the h08 claim.

---

### E. Model Promotion and Registry

**E1. m003 has no standalone YAML config — active parameters exist only in grid output.**

Issue: The model registry describes m003 as: "ma=100, rsi_filter=true, pullback_low stop,
target=3R trailing." The active model does have a strategy YAML file (`pullback_m003.yaml`), but
the values in that file were derived from the grid sweep results rather than written from a
canonical parameter definition. The grid sweep output is a CSV file, not a versioned artefact.
If the grid CSV is lost or overwritten, the provenance of the m003 parameters cannot be
reconstructed from the registry alone.

Why it matters: If a future developer or a future session reads the registry and wants to
understand why ma=100 was chosen over ma=75 or ma=125, the full grid output is needed. That
output is not stored in the registry and is not formally versioned. The registry records what the
model is; it does not record what alternatives were evaluated and why this specific configuration
won.

Corrective action: Store the grid sweep CSV as a formal artefact alongside the manifests. Add a
`grid_output_ref` field to the registry entry for any model that was selected via grid search.
The manifest infrastructure already captures config snapshots — extend it to capture the ranked
grid output (top 20 configurations) as a companion file.

**E2. h08 passed the OOS gate but the promotion path is ambiguous.**

Issue: h08 is a risk engine change (new CHOPPY_BULL regime state in risk.yaml and regime.py).
It is listed in the registry under `hypothesis` with status `passed`. However, the registry's
tier system (active / reference / hypothesis / retired) does not have a clear promotion path for
a risk engine change. The m003 strategy YAML is unchanged. Should h08 be promoted to "active"
as a modification to the risk engine? Should m003 be re-promoted with a version annotation?
Should a new model ID be created (m003_h08)? The checkpoint notes this is unresolved.

Why it matters: The risk engine is shared infrastructure — it affects all strategies, not just
m003. Promoting a risk engine change via the strategy registry is a category error. A change to
`config/risk.yaml` that is specific to m003's validated behaviour but applies globally has
unclear governance. If the same risk engine is later used for m004 or a different strategy, the
choppy_bull regime will apply to all strategies simultaneously, even if it was only validated
for m003.

Corrective action: Before promoting h08, define the governance model for risk engine changes
explicitly: (a) Is choppy_bull regime handling specific to pullback strategies, or universal?
(b) Should risk.yaml support per-strategy regime overrides? (c) Should risk engine changes have
their own registry separate from the strategy-level model registry? Document this decision in
D-0XX before m004 begins.

**E3. No MAR ratio gate for model promotion — m003+h08 passed on E(R) alone.**

Issue: The OOS gate criteria require both WF windows to show positive E(R). m003+h08 passed:
WF-1 OOS 2024 = +2.657R, WF-C OOS 2025 = +0.508R. The full 10-year backtest reveals
MAR=0.07 (annual return / max drawdown = 2.69% / 36.1%). The thesis target for MAR is >0.5,
which is 7 times higher than the observed MAR. The strategy passed the OOS gate criteria as
currently defined but fails by the thesis's own risk-adjusted return standard by a factor of 7.

Why it matters: A strategy with MAR=0.07 that is "passed" in the registry creates a false
impression of readiness for paper trading. If paper trading begins on the basis of this "passed"
status, real time and attention is spent monitoring a strategy that the thesis itself would
classify as structurally inadequate. The OOS gate as currently defined is necessary but not
sufficient for promotion to paper trading.

Corrective action: Add a mandatory MAR ratio gate to the OOS promotion criteria. Suggested
minimum: MAR > 0.3 for Lab validation passage, MAR > 0.5 for paper trading promotion. m003+h08
at MAR=0.07 should be classified as "edge validated, not promotable to paper" — a new registry
status that distinguishes confirmed edge from readiness for deployment.

**E4. "Passed" in the registry conflates edge validation with deployment readiness.**

Issue: The registry field `status: passed` for h08 implies the hypothesis is validated and the
direction is correct. It does not communicate the substantial limitations: MAR=0.07, two OOS
windows only, survivorship-biased universe, and no understanding of the 2023 failure. A future
reader of the registry seeing `status: passed` will reasonably interpret this as "ready to
proceed" without reading the detailed failure rationale and limitations that live in checkpoints
and design documents.

Why it matters: Registry entries are the most frequently consulted artefact in an ongoing
research process. If they convey more confidence than is warranted, they bias future decisions.
A hypothesis that passed a narrow gate on thin evidence should be labelled differently from a
hypothesis that passed on large samples with strong MAR ratios.

Corrective action: Add a `confidence_level` field to the registry: high (>100 OOS trades, MAR
gate passed), medium (50-100 OOS trades, E(R) gate passed), low (<50 OOS trades, gate passed
on minimal evidence). h08 would be rated `low`. This prevents registry "passed" status from
being misread as strong validation.

---

### F. Documentation and Reproducibility

**F1. Model-registry is human-maintained — divergence from actual config is undetected.**

Issue: The registry explicitly states: "CLI runs never write to this file." Every registry entry
is manually created and updated. The registry records `param_change: "use_regime_filter: false
-> true"` for h07a, but there is no automated check that the actual `pullback_m003_h07a.yaml`
file contains `use_regime_filter: true`. If a config file is edited after the registry is
updated, the registry becomes silently wrong. The manifest system captures config snapshots at
run time, but the registry is an independent human-maintained layer.

Why it matters: Over a multi-month project with multiple hypothesis cycles, the probability of
at least one registry-to-config divergence is high. A divergence discovered during m004 planning
could invalidate conclusions drawn from m003 results if the config that was actually run does
not match what the registry records.

Corrective action: Add a validation CLI command: `python cli/validate_registry.py` that reads
each hypothesis entry in the registry, loads the corresponding config YAML (if it exists), and
asserts that the recorded `param_change` fields match the actual config values. Failures should
be loud. This can be run at the start of each session as part of the session start protocol.

**F2. No explicit record of which data version was used for each run.**

Issue: As noted in A3, yfinance data changes retroactively. The manifests capture the config
at run time but do not capture a data fingerprint (e.g., the modification timestamp of each
Parquet file, or a hash of the data range used). There is no way to determine, post-hoc, whether
the grid sweep results and the h08 OOS results were computed on identical underlying data.

Why it matters: This is a reproducibility gap. If a future session attempts to reproduce the
h08 OOS results and gets different numbers, there is no way to determine whether the discrepancy
is due to a code change, a data change, or a configuration difference. Reproducibility is a
prerequisite for confidence in the results.

Corrective action: Extend the manifest system to capture a data fingerprint per run: at minimum,
the last-modified timestamp and row count for each symbol's Parquet file used in the run. A SHA
hash of the full dataset would be ideal but expensive. This is a one-time infrastructure
addition with permanent value.

**F3. Spikes informed design decisions but are not formally linked to hypotheses.**

Issue: Two spikes directly informed m003 design decisions: `spikes/vix_2025_weakness.py` (which
informed the CHOPPY_BULL regime concept for h08) and `spikes/regime_param_sensitivity.py`
(which produced the RF importance rankings used to order h01 through h06). These spikes are
referenced informally in checkpoints and the audit document but are not formally linked to the
registry entries they influenced. A reader of the h08 registry entry cannot trace back to the
VIX spike that motivated it without reading the full checkpoint sequence.

Why it matters: Design traceability matters when revisiting a decision months later. If the
choppy_bull VIX threshold is questioned during m004 ("why 50th percentile?"), the answer lives
in a spike that is not linked from the registry entry. This creates an invisible dependency
between the spike and the decision.

Corrective action: Add a `design_basis` field to registry entries where a spike or deep-dive
directly informed the hypothesis design. For h08: `design_basis: "spikes/vix_2025_weakness.py,
design/12-regime-as-risk-modifier.md, design/13-config-and-experiment-architecture.md"`. This
creates explicit traceability without restructuring the registry format significantly.

**F4. Deep-dives 12 and 13 were added mid-cycle and retroactively changed the hypothesis framing.**

Issue: Design documents 12 (regime-as-risk-modifier) and 13 (config-and-experiment-architecture)
were created after h05 failed and after the entry-gate approach (h07a, h07b) was tested. These
documents formalised the principle that "regimes do not choose strategies — they only adjust
risk and exposure." This principle was then used to retroactively classify h05, h07a, and h07b
as `wrong_model: true`. The principle was correct, but it was articulated after the fact, not
before the experiments were run.

Why it matters: Adding design/12 mid-cycle is not a process failure in itself — discovering
principles through experimentation is legitimate research. The failure is that the principle was
not logged as a process pivot. From the outside, it looks like h07a and h07b were retired
because they failed the OOS gate. The registry records `wrong_model: true`, but a reader cannot
tell whether this classification was applied before or after the results were known. If it was
applied after, the "wrong model" label is post-hoc rationalisation of a failure, not an
independent architectural principle.

Corrective action: When a design principle is discovered mid-cycle that retroactively reclassifies
prior experiments, log it as a formal process pivot in the decisions log (e.g., D-0XX: "Principle
established that entry gates are the wrong model for regime handling — this reclassifies h05,
h07a, h07b as architectural errors, not statistical failures"). This preserves the intellectual
honesty of the discovery while making the timeline explicit.

---

### G. Missing Infrastructure

**G1. No gap-risk model — stops assumed to fill at exact stop price.**

Issue: The backtest engine checks exit conditions daily using closing prices. Stop-loss orders
are assumed to fill at exactly the stop price. In reality, positions with overnight gap risk —
particularly pullback setups that may hold through earnings or macro events — can gap through
the stop price at open. A 1R stop that was placed at $48 on a $50 stock will not fill at $48
if the stock opens at $44 after an earnings miss. The actual loss could be 3R or more on what
was sized as a 1R trade.

Why it matters: Gap risk is the primary mechanism by which 1R risk assumptions break down in
equity trading. The strategy holds overnight by design (it is a swing/positional strategy). The
pullback_low stop method places stops at structural levels that are commonly tested during
adverse opens. The stated risk of 1R per trade is an assumption, not a demonstrated property of
the strategy under realistic execution. At $10k equity, a 3R gap on a single position is a
$300 loss on a trade sized for $100 — three times the intended risk.

Corrective action: Add a gap simulation module to the backtest engine: with a configurable
probability and size distribution, apply gap fills on a fraction of losing trades (e.g., 5% of
stop-outs gap through the stop by 0.5-2R). Report the impact on overall expectancy and max
drawdown. This does not need to be precise — even a conservative gap model is better than
assuming perfect fill.

**G2. No transaction cost sensitivity analysis — commissions assumed effectively zero.**

Issue: The backtest results include no explicit commission or slippage model. At $10k equity with
1R = $100 per trade, a $1 per-side commission on a 100-share lot represents a 1% cost on the
notional trade, which is a non-trivial fraction of the expected 0.045R per trade on a 10-year
basis. A 0.1R commission drag per round trip (entry + exit) on 226 trades would reduce total
expectancy by approximately 22.6R — roughly half the total 10-year gain at the observed MAR.

Why it matters: At Stage 1 account sizes ($10k-$15k), commission drag is not a rounding error.
It is a material component of strategy economics. The 226-trade 10-year backtest reported
+34% total return. With realistic transaction costs, this number could be materially lower. A
strategy with positive E(R) before costs may be negative E(R) after costs at small account sizes.

Corrective action: Add a `commission_model` parameter to the backtest config: flat per-trade,
per-share, or percentage-of-notional. Run the full 10-year backtest and OOS windows with a
conservative commission model (e.g., $1 per trade flat, consistent with most retail brokers).
Report before-cost and after-cost results side by side in all future assessments.

**G3. No position sizing validation — dollar amounts at $10k equity are not inspected.**

Issue: The risk engine computes position sizes as: (equity * r_percent) / (entry - stop). At
$10k equity, 1R = $100. With a pullback_low stop method, stop distances vary by symbol and
volatility. For a $200 stock with a stop 2% below entry ($196), the position size is
$100 / $4 = 25 shares, or $5,000 notional — 50% of portfolio in a single trade. The heat cap
of 5R would theoretically allow up to 5 concurrent positions of this size, meaning 250% of
portfolio notional in aggregate. Margin aside, this concentration profile has never been
explicitly validated or inspected.

Why it matters: At $10k equity, the per-trade dollar allocations could produce extreme
concentration without violating the R-based constraints. The R framework assumes the stop-to-
entry distance is calibrated to position size. If stops are tight relative to position size,
the actual dollar exposure is large relative to account size. This is a practical risk that does
not appear in expectancy metrics but matters for real trading.

Corrective action: Add a position sizing report to the backtest CLI output: for each OOS
window, report the distribution of per-trade notional size as a percentage of equity (min, 25th,
median, 75th, max). Flag any trade where notional exposure exceeded 25% of equity as a
concentration warning. This is a one-page diagnostic, not a structural change.

**G4. No out-of-sample data holdout — all 2015-2026 data has now been seen.**

Issue: The full 10-year backtest (2015-2026) was run as the final assessment of m003+h08. The
checkpoint does not characterise this as a look-ahead event, but it is: the researcher has now
seen how the strategy performs across every year from 2015 to 2026. Any adjustments made during
m004 that are informed by the 2020, 2022, or 2023 failures are implicitly using those periods
as additional IS data. There is no remaining truly unseen data for the pullback strategy in the
US equity market — every available year has been examined.

Why it matters: This is the classical "you have now seen everything" problem in research-phase
systematic trading. Future OOS validation for m004 will require either: (a) waiting for new
live data (2026 forward), which is the correct but slow approach; or (b) treating 2026 forward
as the true OOS holdout and declaring all historical backtesting complete, which requires
discipline about not running retrospective backtests once m004 begins live or paper trading.
Without this discipline, m004 will have no true OOS data.

Corrective action: At the start of m004, formally declare a data holdout policy: all data
through 2025-12-31 is considered seen. The true OOS for m004 is live/paper performance in 2026
forward. Log this as a formal decision (D-0XX). Do not run additional full-history backtests
on m004 configurations unless there is a specific, pre-registered diagnostic question that
requires it.

---

### Summary Scorecard

Rating scale: 1 (poor) — 2 (weak) — 3 (adequate) — 4 (good) — 5 (rigorous)

| Dimension | Score | Rationale |
|---|---|---|
| Data integrity | 2 / 5 | Survivorship-biased universe applied across 10 years with no correction, no data versioning, and no acknowledgment in result tables. This is the most significant unaddressed risk in the entire cycle. |
| Statistical rigor | 2 / 5 | Two OOS windows with 13-35 trades each, no confidence intervals, no Monte Carlo, IS/OOS framing misleading when nothing is fitted. The gate passed but the evidence base is thin. |
| Hypothesis discipline | 3 / 5 | One-change-at-a-time rule followed consistently. WF-mandatory rule added mid-cycle and applied prospectively. h05 inert parameter bug is a serious process control failure. Design/12 principle was articulated post-hoc without a formal process pivot log. |
| Risk engine design | 2 / 5 | Kill switch behaviour in multi-symbol WF runs is unvalidated and distorts OOS results. Regime detection confirmed too slow for bear onset. VIX percentile threshold and r_scale values are unvalidated free parameters. Gap risk and commission drag are unmodelled. |
| Documentation completeness | 3 / 5 | Manifests, registry, checkpoints, and audit document are comprehensive for a Stage 1 project. Key gaps: no data versioning, no spike-to-hypothesis traceability links, no formal process pivot log when design/12 was added mid-cycle, and registry "passed" status conveys more confidence than the evidence supports. |

**Overall assessment:** The m003 cycle produced a legitimate positive signal — the pullback strategy has a real edge in trending bull regimes, and h08 correctly identifies that risk scaling (not entry gating) is the right response to elevated volatility. However, the evidence base for that signal is weaker than the "passed" registry status suggests. The survivorship bias issue alone is sufficient to require a qualified interpretation of all results. Before m004 allocates significant research effort to extending this strategy, the data integrity and statistical rigor gaps identified above should be addressed — not because the results are wrong, but because the current evidence cannot distinguish "this strategy has an edge" from "this strategy has an edge on the stocks that survived to 2025, in the two market environments we most recently experienced, with a risk engine whose multi-symbol behaviour has never been stress-tested."
