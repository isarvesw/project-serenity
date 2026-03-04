# Design: Risk Ladder

**Created:** 2026-03-03
**Status:** CONFIRMED — supersedes `design/09-kill-switch-release.md`
**Source:** `docs/ai-chats/deep-dives/10-kill-switch.md`, `docs/ai-chats/deep-dives/11-risk-ladder.md`
**Related:** `design/12-regime-as-risk-modifier.md`, `design/11-signal-pipeline-architecture.md`

---

## Core Principle

Instead of jumping from normal operation directly to a kill switch (binary),
Serenity uses a **four-state risk ladder** that gradually tightens exposure as
stress accumulates.

> Normal winds → reef sails → storm mode → stay in harbor

Only **R and heat cap** change across states. Strategy logic, entry rules, and
exit rules never change. This keeps the system stable and backtestable.

---

## The Four States (anchored to 20% max drawdown tolerance)

```
State        DD Trigger     Loss Streak    R per Trade    Heat Cap
───────────────────────────────────────────────────────────────────
Normal        < 8%           —              1.0R           5R
Caution       ≥ 8%           6 losses       0.75R          4R
Defensive     ≥ 14%          8 losses       0.5R           3R
Kill Switch   ≥ 20%          10 losses      no new entries  —
```

**Triggers are OR conditions** — either the DD threshold OR the loss streak
triggers the transition. Whichever comes first.

**Loss streak** = consecutive closed losses (no winning trade in between).
This is per-strategy. DD is portfolio-level.

---

## State Descriptions

### 1. Normal — Full Sail
Default operating state. System should spend most of its time here.
- DD < 8%, no abnormal loss streak
- 1R per trade, 5R heat cap
- All signals allowed

### 2. Caution — Reef the Sails
Early warning. System slows slightly but continues gathering trades.
- Triggered: DD ≥ 8% OR 6 consecutive losses
- 0.75R per trade, 4R heat cap
- Purpose: reduce pace while still operating

### 3. Defensive — Storm Mode
Significant stress. Half exposure, still trading.
- Triggered: DD ≥ 14% OR 8 consecutive losses
- 0.5R per trade, 3R heat cap
- Purpose: protect capital while verifying edge still exists

### 4. Kill Switch — Harbor
Capital preservation. No new entries.
- Triggered: DD ≥ 20% OR 10 consecutive losses
- No new trades. Existing trades exit normally.
- Should be rare — the ladder de-risks long before this point.

---

## Recovery Ladder

Climbing back up must be **slower than falling down**. No instant jumps.

```
Kill Switch ──[10 trading day pause]──► Defensive (0.5R)
                                               │
                           [DD < 14% + profitable trades appear]
                                               │
                                           Caution (0.75R)
                                               │
                                    [DD < 5%]
                                               │
                                           Normal (1.0R)
```

### Kill Switch → Defensive
- Mandatory 10 trading day pause (no new entries)
- After pause: restart at Defensive state (0.5R, 3R heat cap)
- Do NOT jump straight to Normal or Caution

### Defensive → Caution
- DD improves below 14%
- At least one profitable trade since entering Defensive
- Automatic — no manual intervention

### Caution → Normal
- DD improves below 5%
- Automatic — no manual intervention

---

## Additional Rule: Lab Promotion Lock

When in **Defensive or Kill Switch state**:
- No new strategy promotions from the Lab to paper/live
- Live environment must stabilize before introducing new strategies
- Prevents experimental ideas entering during instability

---

## Per-Strategy vs Portfolio

| Trigger | Scope |
|---|---|
| Loss streak (consecutive losses) | Per-strategy |
| Drawdown threshold | Portfolio-level |

Each strategy tracks its own loss streak independently. A bad streak in pullback
does not affect mean reversion's streak counter. But portfolio drawdown is shared —
all strategies feel it.

This means a strategy can be in **Defensive** due to its loss streak while the
portfolio DD is still in **Normal** territory. The more conservative state wins.

---

## Relationship to Regime Modifier (design/12)

The risk ladder and the regime modifier are **independent orthogonal layers**:

- **Risk ladder**: triggered by actual performance (DD, loss streaks) — reactive
- **Regime modifier**: triggered by market conditions (SPY MA slope) — proactive

Both affect R and heat cap. They compose multiplicatively:

```
effective_r = base_r × regime_scale × ladder_scale

Example (NEUTRAL regime, Caution state):
  effective_r = 1.0R × 0.5 × 0.75 = 0.375R
```

---

## Implementation Plan

Current `kill_switch.py` is binary (LIVE → HALTED). Needs to become a state machine:

```python
class RiskState(Enum):
    NORMAL = "normal"
    CAUTION = "caution"
    DEFENSIVE = "defensive"
    KILL_SWITCH = "kill_switch"
```

State machine tracks:
- `current_state: RiskState`
- `consecutive_losses: int` (per-strategy)
- `portfolio_drawdown: float` (portfolio-level)
- `kill_switch_triggered_at: int` (trading day count, for cooldown)

Config in `risk.yaml`:
```yaml
risk_ladder:
  normal:
    dd_threshold: 0.08
    r_scale: 1.0
    heat_cap_r: 5
  caution:
    dd_threshold: 0.08
    loss_streak: 6
    r_scale: 0.75
    heat_cap_r: 4
  defensive:
    dd_threshold: 0.14
    loss_streak: 8
    r_scale: 0.5
    heat_cap_r: 3
  kill_switch:
    dd_threshold: 0.20
    loss_streak: 10
  recovery:
    kill_switch_cooldown_days: 10
    defensive_to_caution_dd: 0.14
    caution_to_normal_dd: 0.05
```

---

## Supersedes

- `design/09-kill-switch-release.md` — binary kill switch replaced by graduated ladder
- D-031 — regime-based release replaced by time-based cooldown (10 days)
- D-036 — portfolio kill switch at 20% is now the Kill Switch state of the ladder
