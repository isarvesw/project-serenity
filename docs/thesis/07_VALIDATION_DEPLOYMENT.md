# 07 -- Validation & Deployment

---

## Validation Pipeline

No strategy goes live without passing every stage of this pipeline. There are no shortcuts.

```
┌──────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ BACKTEST │───▶│ WALK-FORWARD │───▶│    PAPER     │───▶│  SMALL LIVE  │───▶│  CONTROLLED  │
│          │    │   TESTING    │    │   TRADING    │    │   CAPITAL    │    │   SCALE-UP   │
└──────────┘    └──────────────┘    └──────────────┘    └──────────────┘    └──────────────┘
   Gate 1           Gate 2              Gate 3              Gate 4              Gate 5
```

---

### Gate 1: Backtest

**What:** Run the strategy on historical data across multiple market regimes.

**Suggested duration:** 4-8 weeks per strategy.

**Requirements:**
- Test across at least 5 years of data (covering at least one major drawdown period).
- Include bull, bear, and sideways market conditions.
- Use realistic slippage (see [06_DATA_STRATEGY.md](06_DATA_STRATEGY.md)).
- Test on the intended universe (not cherry-picked symbols).
- Define logic, clean data, add realistic slippage, run multi-regime tests, stress parameters, perform sensitivity checks.

**Pass Criteria:**
| Metric | Minimum |
|--------|---------|
| Expectancy | > 0.2R |
| Profit Factor | > 1.3 |
| Max Drawdown | < 25% |
| Trade Count | > 100 trades |
| Regime Performance | Positive expectancy in at least 2 of 3 regimes |
| **Parameter Stability** | **Flat performance plateau, not sharp peak** |

**Move on when:** Expectancy clearly positive, no extreme parameter fragility, drawdown tolerable, logic makes market sense.

**Fail = archive the strategy.** Do not tweak until it passes. If the core hypothesis is wrong, adding filters won't fix it.

**Anti-curve-fitting rule:** If you're still tuning after 8 weeks, you're probably curve-fitting. Simplify or discard.

### Parameter Robustness Testing

**The real danger:** Over-tuning entry sensitivity.

Example: Testing 3 vs 4 vs 5 red candles for pullback entry, and picking the one that worked best in 2013-2018. If performance drops sharply when moving from 4 to 5 candles, the strategy is fragile.

**What you want:** Flat performance plateau across parameter ranges, not a sharp peak.

**How to test:**
- Vary each parameter across a reasonable range (e.g., MA length 40-60, pullback depth 3-8%)
- Plot expectancy vs parameter value
- Look for broad plateaus where performance is stable
- Avoid strategies that have narrow "sweet spots" surrounded by poor performance

**Robustness > maximum CAGR.** If 2R target gives 18% CAGR with stable metrics and 2.3R gives 20% CAGR but fragile sensitivity and higher volatility, choose 2R.

---

### Gate 2: Walk-Forward Testing

**What:** Split historical data into rolling in-sample (train) and out-of-sample (test) windows.

**Suggested duration:** 2-4 weeks. This overlaps with backtesting once the pipeline is built.

**Method:**
```
|--- IS Window 1 ---|--- OOS 1 ---|
         |--- IS Window 2 ---|--- OOS 2 ---|
                  |--- IS Window 3 ---|--- OOS 3 ---|
```

- In-sample: optimize parameters (if any).
- Out-of-sample: test with those parameters, no re-optimization.
- Combine all OOS results for evaluation.

**Pass Criteria:**
- OOS performance is at least 50-70% of IS performance.
- No single OOS window has catastrophic drawdown.
- Parameters are relatively stable across windows (no wild swings).

**Purpose:** This gate catches overfitting. A strategy that performs brilliantly in backtest but collapses in walk-forward is curve-fit.

Walk-forward answers: "Is this robust across regimes?" You are not optimizing during walk-forward -- you are checking fragility.

**If walk-forward fails:** Simplify or discard. Do not add complexity to rescue a failing strategy.

---

### Gate 3: Paper Trading

**What:** Run the strategy in real-time with simulated execution (no real money).

**Suggested duration:** 1-3 months. Minimum 30-50 trades for swing systems, whichever comes later. Ideally covers at least 1 volatility regime shift.

**Requirements:**
- Use the actual system infrastructure (data pipeline, signal generation, order management).
- Simulate realistic fills (no perfect execution at signal price).
- Track all metrics as if it were live.

**Pass Criteria:**
| Metric | Minimum |
|--------|---------|
| Expectancy | > 0.15R (slightly lower bar, real-time conditions are harder) |
| Profit Factor | > 1.2 |
| Max Drawdown | Within 1.3x of backtest max drawdown |
| Trade Count | > 30 trades |
| System Reliability | No data gaps, no missed signals, no execution errors |

**Additional Check:** Paper trading validates the *infrastructure* as much as the strategy. If data feeds drop, signals fire late, or the system has bugs -- this is where you find out.

**Paper trading longer than 3 months without learning anything new = procrastination.** Move to small live capital.

---

### Gate 4: Small Live Capital

**What:** Deploy with real money, but at minimum position sizes. This is the real filter.

**Suggested duration:** 3-6 months minimum.

**Capital Allocation:** The smaller of:
- $1,000 - $3,000 total allocated to the strategy
- Or 10-15% of total satellite sleeve

**Minimum sample:** 50-100 trades (swing). Must cover multiple market conditions and at least one drawdown period.

**Purpose:** Real money introduces:
- Actual slippage and fills
- Emotional response to real losses
- Broker-specific quirks (order types, fill quality, etc.)

**Pass Criteria:**
| Metric | Minimum |
|--------|---------|
| Expectancy | > 0.15R |
| Profit Factor | > 1.2 |
| Max Drawdown | Within 1.5x of backtest max drawdown |
| Metric Stability | Metrics should not degrade significantly vs paper trading |
| Trade Count | 50-100 trades |

---

### Gate 5: Controlled Scale-Up

**What:** Gradually increase position sizes and capital allocation.

**Scaling is based on:**
1. **Sample size** -- enough trades to be statistically meaningful (100+)
2. **Metric stability** -- consistent performance over the sample
3. **Time exposure** -- performance across different market conditions

**Scaling is NOT based on:**
- Recent profits (early profits are statistically meaningless)
- Gut feeling
- Impatience

**Scaling too fast kills more systems than bad logic.**

**Scale-Up Protocol:**
| Step | Action |
|------|--------|
| 1 | Increase risk per trade by 25% (e.g., 1% → 1.25%) |
| 2 | Monitor for 30+ trades |
| 3 | If metrics hold, increase another 25% |
| 4 | Repeat until target sizing is reached |
| 5 | Never exceed max risk per trade (2% stocks, 1% options) |

---

## Realistic Timeline Per Strategy

| Phase | Duration | Cumulative |
|-------|----------|------------|
| Backtest | 4-8 weeks | ~2 months |
| Walk-forward | 2-4 weeks | ~3 months |
| Paper trading | 1-3 months | 4-6 months |
| Small live capital | 3-6 months | 7-12 months |
| Scaling | Ongoing | Year 1+ |

**Realistically: 6-12 months before full confidence per strategy.** That's normal. Professionals often take longer.

### Timeline by Strategy Type
- **Swing systems:** Faster validation (more trades per month)
- **Positional systems:** Slower validation (fewer trades). May require 9-12 months before scaling.

### Minimum Criteria Before Scaling

| Criterion | Minimum |
|-----------|---------|
| Trade count | >= 50 trades |
| Drawdown exposure | >= 1 drawdown experienced |
| Volatility shift | >= 1 volatility regime shift |
| Metric stability | Metrics stable across the sample |

**Time + data > feelings.** If a strategy can't survive 6 months of real markets, a drawdown, boredom, and no tinkering -- it doesn't deserve capital.

### Practical Approach

Run 1-2 strategies in parallel during validation. Total timeline to confident deployment: ~12 months. That's fast in systematic trading terms.

---

## Capital Stages & Milestones

| Stage | Capital Range | Focus | Key Milestones |
|-------|--------------|-------|----------------|
| **Stage 1** | $5k - $15k | Learning & Research | Data pipeline built, first strategy backtested, walk-forward passed |
| **Stage 2** | $20k - $40k | Serious Validation | Paper trading live, 2-3 strategies validated, risk engine operational |
| **Stage 3** | $60k - $150k | Live Systematic | Small live capital deployed, all infrastructure automated, quarterly review cycle active |
| **Stage 4** | $150k+ | Scaled Operation | Full position sizing, multi-strategy portfolio, potential cloud deployment |

**Critical mindset for Stage 1:**
> Treat early phase like R&D, not income generation.

The $5k-$15k is a research budget. The goal is to build and validate the system, not to generate returns. Losses at this stage are tuition, not failures.

---

## 12-Month Roadmap

### Q1: Foundation (Months 1-3)

**Deliverables:**
- [ ] Data pipeline operational (ingest, clean, store daily OHLCV)
- [ ] Backtesting engine functional (event-driven, slippage, metrics)
- [ ] First swing strategy designed, coded, and backtested
- [ ] Walk-forward testing framework built
- [ ] Basic performance metrics reporting

**Success Criteria:** Can run a backtest end-to-end with realistic assumptions and generate a full performance report.

### Q2: Strategy & Risk (Months 4-6)

**Deliverables:**
- [ ] Risk engine operational (position sizing, exposure limits, kill switches)
- [ ] Positional trend strategy designed and backtested
- [ ] Portfolio-level backtesting (multiple strategies simultaneously)
- [ ] Regime filter implemented (basic market condition awareness)
- [ ] Strategy correlation analysis

**Success Criteria:** Can run a multi-strategy backtest with risk management and produce portfolio-level metrics.

### Q3: Paper Automation (Months 7-9)

**Deliverables:**
- [ ] Paper trading system live (signals generated daily, simulated execution)
- [ ] Automated trade journal capturing all paper trades
- [ ] Live metric tracking and dashboard (basic)
- [ ] Validation of paper results vs backtest expectations
- [ ] Infrastructure reliability proven (no missed days, no data gaps)

**Success Criteria:** System runs autonomously for 2+ months, generating signals and tracking performance without manual intervention.

### Q4: Live & Scale (Months 10-12)

**Deliverables:**
- [ ] Small live capital deployed ($1k-$3k per validated strategy)
- [ ] Controlled scaling protocol active
- [ ] Optional: third strategy (breakout) developed and tested
- [ ] Quarterly review process established
- [ ] Full system documentation and runbooks

**Success Criteria:** At least one strategy running live with real capital, metrics tracking, and a clear process for scaling.

---

## Quarterly Review Process

Every quarter (starting from Q2), conduct a formal review:

1. **Metric Review:** Compare actual performance vs expectations for each strategy.
2. **Kill Switch Check:** Are any strategies approaching kill switch thresholds?
3. **Infrastructure Audit:** Any data gaps, system failures, or reliability issues?
4. **Strategy Pipeline:** Are there new strategies ready for promotion from backtest to paper?
5. **Capital Allocation:** Should allocation between core and satellite change?
6. **Risk Parameter Review:** Are position sizing and risk limits still appropriate?
7. **Tooling & Cost Review:** Is the data/tool spend justified by the value delivered?

**Output:** Written summary document stored in the system. Decisions documented and dated.

---

## Further Reading

**See also:**
- [ai-chats/deep-dives/timelines.md](../ai-chats/deep-dives/timelines.md) for detailed timeline discipline discussion and phase duration guidance
- [ai-chats/deep-dives/backtest-boundaries.md](../ai-chats/deep-dives/backtest-boundaries.md) for what to test/tune during backtesting and walk-forward phases
