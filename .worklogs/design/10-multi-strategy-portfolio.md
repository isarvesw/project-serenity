# Design: Multi-Strategy Portfolio & Equity Curve Balancing

**Created:** 2026-03-03
**Status:** FUTURE — context and direction established
**Related:** `design/09-kill-switch-release.md`, `design/08-market-regime-filter.md`

---

## Core Insight

**Don't judge individual strategies against SPY buy-and-hold.**

A single strategy in isolation will always have periods where it sits out —
and that's correct behavior. The flat line in the 2021–2024 pullback backtest
isn't a bug; it's the regime filter and kill switch doing their jobs. The
problem is the framing: we're comparing a *partial* instrument to a
*full-time* benchmark.

The right unit of analysis is the **portfolio**, not the strategy.

---

## The Regime-Strategy Matrix

Each strategy has a natural regime affinity. All strategies run in all regimes —
but at different exposure levels. No strategy is fully switched off.

```
Regime          Pullback       Mean Reversion    Breakout       Volatility
─────────────────────────────────────────────────────────────────────────────
Bull (trend)    full exposure  reduced            full exposure  reduced
Neutral (chop)  reduced        full exposure      reduced        full exposure
Bear            minimal        full exposure      minimal        full exposure
```

Per `design/12-regime-as-risk-modifier.md`: regime adjusts R scale and heat cap,
not strategy on/off. "Minimal" means ~0.25× normal position size — the strategy
stays active and calibrated, but risk is tightly controlled.

In a 3–5 strategy portfolio, the aggregate equity curve should be:
- Smoother than any individual strategy
- Lower maximum drawdown (regime diversification)
- More consistent returns across calendar years

---

## Kill Switch Interaction at Portfolio Level

The kill switch correctly protects capital *per strategy*. When pullback is
halted, that capital isn't idle — it's available for mean reversion or
breakout to deploy. This reframes the kill switch from "strategy is broken"
to "strategy is in standby — portfolio still active."

Key implication: **the kill switch release timeline matters less** in a
multi-strategy portfolio because the capital isn't sitting uninvested. The
protection is still valuable (avoid deploying into a broken strategy) but
the urgency to re-engage quickly is lower.

---

## Performance Measurement Framework

### Wrong question
> "Does pullback_minimal beat SPY?"

### Right questions
> "Does pullback_minimal contribute positively to portfolio Sharpe?"
> "Does the portfolio of strategies beat SPY on a risk-adjusted basis?"
> "Does adding strategy X reduce portfolio drawdown?"

### Metrics that matter at portfolio level
- **Portfolio Sharpe ratio** (vs individual strategy Sharpe)
- **Correlation between strategy equity curves** (lower = better diversification)
- **Max drawdown of portfolio** (should be less than any individual strategy)
- **Calmar ratio** (annualized return / max drawdown)
- **Regime-conditional returns** (how does the portfolio perform in each regime?)

---

## Implementation Roadmap

### Phase 1 (current): Single strategy backtests
- ✅ Validate each strategy independently
- ✅ Understand regime behavior per strategy
- ✅ Build intuition for what "good" looks like per strategy

### Phase 2 (next): Multi-strategy backtests
- Run pullback + mean_reversion simultaneously (already supported by engine)
- Plot combined equity curve vs individual curves vs SPY
- Measure correlation and diversification benefit
- Risk engine already supports multi-strategy: cluster limits, heat tracking
  are portfolio-level, not per-strategy

### Phase 3 (future): Portfolio-level optimization
- Capital allocation between strategies (equal weight vs regime-adaptive)
- Dynamic regime-based allocation: increase weight on regime-appropriate strategy
- Portfolio-level kill switch (vs per-strategy) — halt all if total drawdown too large
- Walk-forward validation of multi-strategy portfolio

### Phase 4 (live): Paper → Live transition
- Paper trade all strategies simultaneously
- Monitor per-strategy and portfolio-level metrics
- Graduated live deployment: one strategy at a time

---

## Connection to Kill Switch Paper Trading Mode

See `design/09-kill-switch-release.md`.

In a multi-strategy context, the paper trading mode for a halted strategy
serves a dual purpose:
1. Provides evidence for kill switch release
2. Maintains the strategy's "market awareness" — it stays calibrated even
   while not risking capital

When re-engaging from paper to live, the transition should be gradual:
e.g. start at 50% position size for the first 10 trades, then full size
once the strategy has demonstrated live performance matches paper performance.

---

## Near-Term Experiment

Before building portfolio infrastructure, run a quick multi-strategy backtest
to see if the equity curves are actually uncorrelated:

```bash
PYTHONPATH=src python cli/backtest.py \
  --universe liquid_sp500 \
  --start-date 2021-01-01 \
  --end-date 2024-12-31
  # (no --strategy flag = runs all enabled strategies)
```

This will show whether mean_reversion fills in the gaps left by pullback
during 2022–2024. If the combined equity curve is smoother, the thesis
is validated empirically.
