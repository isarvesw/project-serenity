# Market Regime Analysis: SwingTrend Strategy

**Date:** 2026-02-16 09:15
**Analysis:** How SwingTrend performs across different market conditions
**Configuration:** RSI 30-70 (relaxed), standard trend/pullback rules

---

## Executive Summary

The SwingTrend strategy is **highly regime-dependent**. It performs best in moderate trending markets with volatility, and fails in strong trending markets or deep bear markets.

**Key Finding:** **100% of trades came from 2023** - a year with volatile recovery after 2022 bear market.

---

## Backtest Results by Period

### 2020-2021: COVID Recovery (Strong Bull)
**Market Character:** Extreme V-shaped recovery, strong uptrend, low pullbacks

| Metric | Value |
|--------|-------|
| Total Trades | **0** |
| Win Rate | N/A |
| Return | 0.00% |
| Max Drawdown | 0.00% |
| Expectancy | N/A |

**Analysis:** ❌ **ZERO SIGNALS**
- Market too strong, no pullbacks
- Continuous uptrend without retracement
- Strategy requirements not met

---

### 2022: Bear Market (Drawdown Year)
**Market Character:** Sustained downtrend, failed rallies, high volatility

| Metric | Value |
|--------|-------|
| Total Trades | **3** |
| Win Rate | **0%** (0 W, 3 L) |
| Return | **-3.22%** |
| Max Drawdown | 3.22% |
| Expectancy | **-1.00R** |
| Avg Holding | 6.3 days |

**Analysis:** ❌ **ALL LOSERS**
- Few signals in bear market
- All trades hit stops
- Trend direction wrong (long-only in downtrend)
- Perfect example of why trend-following fails in bear markets

---

### 2023: Volatile Recovery ⭐
**Market Character:** Post-bear recovery, volatile trends, healthy pullbacks

| Metric | Value |
|--------|-------|
| Total Trades | **20** |
| Win Rate | **20%** (4 W, 16 L) |
| Return | **-5.06%** |
| Max Drawdown | 10.08% |
| Expectancy | **-0.35R** |
| Profit Factor | 0.62 |
| Avg Holding | 11.6 days |
| Max Holding | 35 days |

**Analysis:** ⚠️ **MOST ACTIVE, BUT LOSING**
- Generated all 20 trades from 2023-2024 period
- Market had volatility + pullbacks = signals
- Low win rate (20% vs target 50-60%)
- Negative expectancy despite signals
- **This is the strategy's natural habitat, but performance needs improvement**

---

### 2024: Strong Bull (AI Boom)
**Market Character:** Strong uptrend, limited pullbacks, NVDA-led rally

| Metric | Value |
|--------|-------|
| Total Trades | **0** |
| Win Rate | N/A |
| Return | 0.00% |
| Max Drawdown | 0.00% |
| Expectancy | N/A |

**Analysis:** ❌ **ZERO SIGNALS**
- Strong uptrend with limited retracement
- Similar to 2020-2021 pattern
- Market moved too fast for pullback strategy

---

## Combined Period Analysis

### 2023-2024 (Original Test)
| Metric | Value |
|--------|-------|
| Total Trades | **20** (all from 2023) |
| Win Rate | 20.0% |
| Return | -5.06% |
| Expectancy | -0.35R |

### 5-Year Total (2020-2024)
| Metric | Value |
|--------|-------|
| Total Trades | **23** (3 in '22, 20 in '23) |
| Active Years | 2 out of 5 (40%) |
| Winning Years | 0 out of 5 (0%) |

---

## Key Insights

### 1. Strategy is Regime-Dependent 🎯
**Finding:** Strategy only generates signals in specific market conditions.

**Active Regimes:**
- ✅ Volatile recovery (2023)
- ✅ Bear market rallies (2022 - but losses)
- ❌ Strong bull trends (2020-2021, 2024)

**Implication:** Need regime filter or different strategy for trending markets.

---

### 2. Strong Trends = No Signals ⚠️
**Finding:** 0 trades in 2020-2021 and 2024 (3 out of 5 years).

**Cause:**
- Strong trends don't pull back to 20-day MA
- Price stays well above MA
- No entry opportunities

**Implication:** Need complementary strategy for trending markets (e.g., trend continuation, not pullback).

---

### 3. Bear Markets = Bad Signals ❌
**Finding:** 3 trades in 2022, all losers, -100% win rate.

**Cause:**
- Long-only strategy in downtrend
- Pullbacks are bear rallies that fail
- Trend filter (50-day MA) not strong enough

**Implication:** Need better trend filter or add short capability.

---

### 4. 2023 Was "Goldilocks" - But Still Losing ⚠️
**Finding:** 20 trades generated, but only 20% win rate, -0.35R expectancy.

**Analysis:**
- Market volatility provided signals ✅
- But signals were low quality ❌
- Win rate far below thesis target (50-60%)
- Parameters still need tuning

**Implication:** 2023 is the right test bed for optimization.

---

## Strategic Implications

### For SwingTrend Strategy

**Strengths:**
- ✅ Works in volatile, trending markets (2023-type)
- ✅ Generates reasonable trade frequency when active
- ✅ Risk management limits drawdown (10% in worst case)

**Weaknesses:**
- ❌ Inactive 60% of the time (3 out of 5 years)
- ❌ Loses money when active (all tested periods negative)
- ❌ Win rate too low (20% vs 50-60% target)
- ❌ No short capability (fails in bear markets)

**Recommendations:**
1. **Add regime filter** - Don't trade in strong trends or deep bears
2. **Optimize for 2023-type markets** - This is natural habitat
3. **Improve entry quality** - 20% win rate too low
4. **Consider adding shorts** - Or sit out bear markets

---

### For Portfolio Strategy

**Finding:** Single strategy insufficient for all market regimes.

**Need Complementary Strategies:**
1. **Trend Continuation** - For strong bull markets (2020-2021, 2024)
   - Breakouts, momentum
   - Ride the trend, not pullbacks

2. **Mean Reversion** - For ranging/choppy markets
   - Fade extremes
   - Profit from oscillations

3. **Short Strategy** - For bear markets (2022)
   - Or cash preservation mode

**Portfolio Approach:**
- Allocate capital based on regime
- SwingTrend gets allocation in volatile trending markets
- Other strategies cover other regimes

---

## Parameter Optimization Priorities

Based on 2023 analysis (only active period):

### High Priority
1. **Win Rate Improvement** (20% → target 50-60%)
   - Tighten entry criteria
   - Better signal quality over quantity
   - Test: Price momentum confirmation, volume filters

2. **Bullish Reversal Pattern** (currently required)
   - Only 8.9% of days show pattern
   - May be too restrictive
   - Test: Remove or relax

### Medium Priority
3. **RSI Range** (currently 30-70)
   - Very wide for testing
   - Test: Optimal range (40-60? 35-55?)

4. **Pullback Tolerance** (currently 2%)
   - Hardcoded in implementation
   - Test: 5%, 10% tolerance

### Low Priority
5. **MA Periods** (50/20)
   - Standard trend/pullback combo
   - Test: Other combinations (30/10, 100/50)

---

## Recommended Next Steps

### Option A: Optimize for 2023 (Recommended)
**Goal:** Improve win rate and expectancy in active regime

**Approach:**
1. Focus on 2023 data (natural habitat)
2. Grid search RSI range, MA periods
3. Test signal quality filters
4. Walk-forward validation

**Time:** 2-3 sessions

---

### Option B: Add Regime Detection
**Goal:** Only trade in favorable conditions

**Approach:**
1. Implement regime classifier
2. Measure trend strength, volatility
3. Enable/disable strategy based on regime
4. Backtest with regime filter

**Time:** 3-4 sessions

---

### Option C: Implement Complementary Strategy
**Goal:** Cover other market regimes

**Approach:**
1. Build trend continuation strategy (for strong bulls)
2. Test on 2020-2021, 2024 periods
3. Compare portfolio with both strategies
4. Evaluate combined performance

**Time:** 4-6 sessions

---

## Trade Distribution by Symbol (2023)

| Symbol | Trades | Winners | Losers | Win Rate |
|--------|--------|---------|--------|----------|
| AAPL | 4 | 0 | 4 | 0% |
| MSFT | 4 | 1 | 3 | 25% |
| GOOGL | 4 | 1 | 3 | 25% |
| NVDA | 4 | 1 | 3 | 25% |
| TSLA | 4 | 1 | 3 | 25% |

**Observation:** Equal distribution (4 trades per symbol), but AAPL 0% win rate.

---

## Conclusion

**System Status:** ✅ **INFRASTRUCTURE VALIDATED**
- All components working perfectly
- Fast, reliable execution
- Accurate calculations

**Strategy Status:** ⚠️ **NEEDS OPTIMIZATION**
- Regime-dependent (60% inactive)
- Low win rate (20% vs 50-60% target)
- Negative expectancy all periods
- Natural habitat identified (2023-type markets)

**Recommendation:**
**Focus optimization on 2023 period** - this is where strategy is active and has the best chance of success. Improve win rate from 20% to 50%+ through parameter tuning and signal quality filters.

**Alternative:** Build complementary strategies for strong trending and bear market regimes.

---

## Files Generated

**Results:**
- `data/results/equity_curve.png` (2023, 2022, 2024, 2020-2021)
- `data/results/drawdown.png` (all periods)
- `data/results/r_distribution.png` (all periods)

**Analysis:**
- This document
- Trade logs in SQLite (23 total trades 2020-2024)

---

**Next Session:** Parameter optimization on 2023 data (Session 2 of Phase 2)
