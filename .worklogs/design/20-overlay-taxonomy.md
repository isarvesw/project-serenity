# Overlay Taxonomy

**Status:** CONFIRMED (taxonomy defined; implementation of non-strategy overlay groups deferred)

**Date:** 2026-03-04

**See also:**
- `design/16-manifest-as-run-spec.md` — run spec composition
- `design/19-model-tuning-process.md` — how overlays feed into hypothesis testing

---

## Context

The overlay system started as a way to modify strategy configs at run time. Through design discussion, the concept expanded: overlays are composable modifications that can target any layer of the system — signal filters, trade mechanics, risk control, position sizing, and more.

---

## Taxonomy

```
Filter overlays     →  entry/exit gates that allow or block a trade
                        examples: RSI gate, ADX gate, earnings avoidance,
                        regime gate, volume threshold, sector exclusion

Bracket overlays    →  trade structure once a signal is triggered
                        examples: entry trigger (prior day high vs. breakout),
                        stop method (pullback_low vs. ATR), target R,
                        trailing stop activation threshold

Risk overlays       →  risk ladder behaviour and kill switch sensitivity
                        examples: ladder DD thresholds, loss streak triggers,
                        kill switch cooldown, caution→normal recovery threshold

Sizing overlays     →  position sizing and R-scaling
                        examples: r_percent, r_scale per ladder state (e.g.
                        0.25R instead of 0.5R during neutral/bear regimes)

Universe overlays   →  symbol set restrictions        [future]
                        examples: sector filter, market cap tier, exclude list

Execution overlays  →  fill realism and cost assumptions  [future]
                        Two distinct phenomena:
                        - Slippage: entry/exit fills at worse price than signal
                          price due to spread, market impact, or timing
                          (e.g. signal at prior day high but fill 0.1% above it)
                        - Gap risk: overnight gaps through stop — stock opens
                          beyond the stop level after bad news so actual loss
                          exceeds 1R (e.g. stop at $95, opens at $88)

                        Example fields:
                          slippage_model:  none | fixed_bps | pct_of_atr
                          gap_risk_model:  none | historical_gap_distribution
                          commission:      none | per_share | per_trade

                        Today the backtest assumes perfect fills at signal price
                        — no slippage, no gap-through-stop. Execution overlays
                        allow stress-testing fill realism: "what if fills are
                        5bps worse?" or "what if 10% of stop-outs gap through
                        by 0.5R?" Slippage and gap risk are the primary
                        motivators for this overlay group. Matters most at
                        paper/live stages when comparing simulated vs. actual
                        fills. For Stage 1 research, perfect-fill assumption
                        is acceptable.

Regime overlays     →  regime classification overrides [future]
                        examples: force "bear" during specific date ranges
                        for stress testing
```

---

## Why These Groups

- **Filter and bracket overlays** split what was previously one "strategy overlay" group. The split is justified because they have different composition semantics: filters are binary additive gates (stack as many as you want, order doesn't matter), bracket overlays are value overrides (two overlays changing the same field conflict — last write wins).

- **Risk and sizing overlays** are separate because risk controls *when* to act (ladder state transitions) while sizing controls *how much* to act (R values). These are independent concerns.

- **Universe, execution, and regime overlays** are named now but not implemented — the taxonomy is established so future work has a defined home.

---

## Composition Semantics

| Overlay Group | Composition Rule |
|---|---|
| Filter | Additive — multiple filters AND together |
| Bracket | Last-write-wins on conflicting fields |
| Risk | Merge with base risk config — conflicting fields overridden |
| Sizing | Merge with base sizing — conflicting fields overridden |
| Universe | TBD (future) |
| Execution | TBD (future) |
| Regime | TBD (future) |

---

## Current Implementation State

Only strategy-level overlays exist today (a mix of filter and bracket concerns, not yet split into separate groups). Risk, sizing, universe, execution, and regime overlays are not implemented. The overlay system needs extending to patch risk config fields before risk/sizing overlays can be realised.

---

## Implementation Gap

Today overlays touch strategy config only. To support risk and sizing overlays, the overlay application logic needs to patch risk config fields too. This is a concrete implementation task when risk/sizing overlay experiments are needed.

---

## Decision Reference

`01-decisions-log.md` D-049
