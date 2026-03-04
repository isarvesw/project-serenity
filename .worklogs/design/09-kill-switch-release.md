# Design: Kill Switch Release Mechanism

**Created:** 2026-03-03
**Status:** SUPERSEDED — see `design/14-risk-ladder.md`
**Related:** `src/serenity/domain/risk/kill_switch.py`, `src/serenity/domain/market/regime.py`

---

## ⚠️ Superseded

This doc described a binary kill switch (LIVE → HALTED). The design has been
replaced by the **four-state risk ladder** in `design/14-risk-ladder.md`:
Normal → Caution → Defensive → Kill Switch, with graduated R and heat cap
reductions at each level. Release is time-based (10-day cooldown), not
regime-based. Kept for historical reference only.

---

## ⚠️ Original Flag (now resolved)

D-031 proposed regime recovery (BULL + N-day confirmation) as the release
condition for all three triggers. This is now FLAGGED because it leaks
regime-switching logic into the kill switch.

Per `design/12-regime-as-risk-modifier.md` and D-033: regime is a risk modifier,
not a strategy gate. Tying kill switch release to "regime turns BULL" is regime
switching by another name. The kill switch is a **performance safety valve** —
its release should be performance-based or time-based, not regime-based.

Proposed direction for reconsideration:
- Release based on rolling window naturally flushing (old bad trades age out)
- OR time-based cooldown after trigger (N trading days, regime-agnostic)
- OR paper trading mode recovery (future — requires live execution layer)

This doc is kept for historical reference. Decisions D-031 is FLAGGED.
Resolution needed before implementation.

---

## Problem

The kill switch has no release mechanism. Once triggered, it fires on every
subsequent signal for the rest of the backtest run because:

- `self._trades` is a cumulative list — only grows, never shrinks
- The rolling window (last 40 trades) permanently includes bad trades from the
  period that triggered the switch
- Result: 2.5 years of zero activity in the 2021–2024 backtest — the kill
  switch fired in late 2021/2022 and never recovered

---

## Root Cause Analysis

The three triggers have different root causes and therefore need different
release conditions:

| Trigger | Root cause | Wrong release | Right release |
|---|---|---|---|
| Max drawdown | Strategy equity fell too far | N/A | Own drawdown recovers below threshold |
| Negative expectancy | Rolling trades showed bad mean R | Equity recovery (circular) | Regime turns BULL |
| Low profit factor | Rolling trades showed bad PF | Equity recovery (circular) | Regime turns BULL |

For expectancy and profit factor: waiting for equity recovery is circular —
you can't get good trades to improve the rolling window if you're blocked from
trading. The **regime is the causal driver** of bad performance, so a regime
change is the right release signal.

---

## Proposed Design

### Release conditions (per trigger)

```
Kill switch trigger        Release condition
─────────────────────────────────────────────────────────────
Max drawdown               Regime turns BULL (+ N-day confirmation)
Negative expectancy        Regime turns BULL (+ N-day confirmation)
Low profit factor          Regime turns BULL (+ N-day confirmation)
```

**Why not equity recovery for max drawdown?**
When the kill switch fires, trading halts. Open positions eventually close.
Equity becomes 100% cash and sits flat — the drawdown percentage is frozen.
It can never recover without trading, and you can't trade without releasing
the switch. Same circularity as the expectancy/PF case.

**Why regime recovery for all three?**
The root cause of all three triggers in a systematic equity strategy is
almost always adverse market conditions. When conditions resolve (regime
turns BULL and stays there), the strategy earns another chance. The N-day
confirmation window prevents re-engaging on a brief regime tick-over.

### State machine (per strategy)

```
LIVE ──[trigger]──► HALTED ──[release condition met]──► LIVE
                      │
                      └──[future: paper trading mode]──► PAPER
                                      │
                              [paper trades show recovery]
                                      │
                                      ▼
                                    LIVE
```

### Kill switch state tracking

The `KillSwitchMonitor` needs to track:
- `_triggered: bool` — whether currently halted
- `_trigger_reason: str` — which condition fired (drawdown / expectancy / PF)
- `_halted_since: int` — trade count when halted (for diagnostics)

The `RiskEngine` passes the current regime to `KillSwitchMonitor.check()` so
the release evaluation can use it.

### Config additions (risk.yaml)

```yaml
kill_switches:
  regime_recovery_days: 10         # BULL days required before release
  max_drawdown:
    multiplier: 1.5
  negative_expectancy:
    rolling_trades: 40
    threshold_r: -0.15
  low_profit_factor:
    rolling_trades: 40
    threshold: 0.75
```

---

## Future Extension: Paper Trading Mode

When the live execution layer is built, the kill switch release should use
paper trading evidence rather than (or in addition to) regime recovery:

1. Kill switch fires → strategy switches to **paper mode**
2. Strategy continues generating signals, simulates fills, tracks P&L — no
   real capital at risk
3. When rolling paper trades show recovery (positive expectancy over N trades),
   release the switch and re-engage live

Why this is better than pure regime-based release:
- Evidence-based: the strategy has to *prove* it's working again, not just
  wait for market conditions to improve
- Avoids re-engaging into a false dawn (regime looks bullish but strategy
  setup isn't firing cleanly)
- Provides continuous health monitoring even when live capital is protected

**Implementation note:** requires dual-mode state in the execution engine
(live positions vs paper positions per strategy). Non-trivial — defer to live
execution layer where the architecture will be richer.

---

## Implementation Plan (near term)

1. Add `_triggered` and `_trigger_reason` state to `KillSwitchMonitor`
2. Add `release_threshold` to `MaxDrawdownSwitch` config model
3. Add `release_on_regime_recovery` flag to expectancy/PF config models
4. `KillSwitchMonitor.check()` accepts current `MarketRegime`
5. When triggered: skip the full check, only evaluate release condition
6. `RiskEngine.evaluate()` passes regime to kill switch check
7. Log clearly when kill switch releases (WARNING level, same as trigger)

---

## Open Questions

- Should release reset the rolling trade window (clear bad trades from memory)?
  Argument for: gives the strategy a clean slate after regime recovery.
  Argument against: preserves continuity, prevents gaming.
  **Leaning toward: no reset — the window will naturally flush as new trades come in.**

- Should there be a minimum "cooldown" even after release conditions are met?
  E.g. regime must be BULL for at least 10 trading days before release.
  **Leaning toward: yes, 10-day confirmation window to avoid whipsawing.**
