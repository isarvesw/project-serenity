# Multi-Strategy Implementation Plan

**Created:** 2026-02-16 09:30
**Status:** ACTIVE - Starting after Session 1 validation
**Goal:** Build portfolio of complementary strategies, validate multi-strategy infrastructure, then walk-forward test 2015-2025

---

## Strategy

Based on Session 1 findings, we need strategies that cover different market regimes:

**SwingTrend (Existing):**
- ✅ Active in volatile trending markets (2023)
- ❌ Inactive in strong trends (2020-2021, 2024)
- ❌ Loses in bear markets (2022)

**Strategy Portfolio Goal:**
- Coverage across all market regimes
- Multiple uncorrelated approaches
- Diversified risk and return streams

---

## Implementation Sequence

### Session 2: Second Strategy - Breakout/Momentum
**Goal:** Capture strong trending markets (2020-2021, 2024)

**Strategy Choice: Breakout**
- Targets: Markets SwingTrend misses (strong uptrends)
- Entry: New highs, momentum confirmation
- Natural complement to pullback strategy

**Tasks:**
1. Create `src/serenity/strategy/breakout.py`
2. Implement signal logic (20/50-day high breakouts)
3. Configuration: `config/strategies/breakout.yaml`
4. Write comprehensive tests (~15 tests)
5. Backtest on 2020-2021, 2024 (where SwingTrend failed)
6. Compare to SwingTrend performance

**Success Criteria:**
- Generates trades in 2020-2021, 2024
- Different trade timing vs SwingTrend
- Positive expectancy in strong trends

**Time Estimate:** 4-6 hours

---

### Session 3: Third Strategy - Mean Reversion
**Goal:** Capture ranging/oversold conditions

**Strategy Choice: Mean Reversion**
- Targets: Oversold bounces, range-bound markets
- Entry: RSI <30, price near support
- Diversifies from trend-following approaches

**Tasks:**
1. Create `src/serenity/strategy/mean_reversion.py`
2. Implement signal logic (RSI + Bollinger Bands)
3. Configuration: `config/strategies/mean_reversion.yaml`
4. Write comprehensive tests (~15 tests)
5. Backtest on mixed periods
6. Analyze correlation with other strategies

**Success Criteria:**
- Generates signals in different conditions vs others
- Low correlation with trend strategies
- Positive expectancy in ranging markets

**Time Estimate:** 4-6 hours

---

### Session 4: Multi-Strategy Infrastructure Testing
**Goal:** Validate portfolio management with multiple strategies

**Tasks:**
1. Test simultaneous signal generation (all 3 strategies)
2. Validate risk management with multiple strategies
3. Test capital allocation across strategies
4. Verify strategy metrics tracking
5. Test position limits per strategy
6. Validate analytics with strategy breakdown

**Test Scenarios:**
- Multiple strategies signal same day
- Capital constraints (can't take all signals)
- Risk limits apply across portfolio
- Strategy heat caps working
- Correlation analysis

**Success Criteria:**
- All 3 strategies run simultaneously
- Risk management handles multi-strategy correctly
- Analytics show per-strategy breakdown
- No conflicts or edge cases

**Time Estimate:** 2-3 hours

---

### Session 5-6: Walk-Forward Framework
**Goal:** Implement and test walk-forward validation (2015-2025)

**Current Status:** Code exists (`backtest/walk_forward.py`) but 0% test coverage

**Tasks:**
1. Write comprehensive tests for walk_forward.py (~20 tests)
2. Test train/test split logic
3. Test rolling window advancement
4. Test parameter optimization integration
5. Verify metrics aggregation across windows
6. Document walk-forward results format

**Success Criteria:**
- Walk-forward module >80% test coverage
- Can split 10-year period into windows
- Results validate properly
- Clear reporting of in-sample vs out-of-sample

**Time Estimate:** 4-6 hours

---

### Session 7-8: 10-Year Walk-Forward Backtest (2015-2025)
**Goal:** Validate all strategies over extended period with walk-forward

**Configuration:**
- **Period:** 2015-01-01 to 2025-01-01 (10 years)
- **Train Window:** 2 years
- **Test Window:** 1 year
- **Step:** 1 year (rolling)
- **Reoptimization:** Each step

**Strategies:**
- SwingTrend (pullback/momentum)
- Breakout (trend continuation)
- Mean Reversion (oversold bounces)

**Analysis:**
1. Per-strategy performance across full period
2. Portfolio performance (all strategies combined)
3. Regime analysis (which strategy when)
4. Correlation between strategies
5. Parameter stability (walk-forward)
6. Drawdown analysis
7. Sharpe ratio by period

**Expected Outcomes:**
- 10 years of validated results
- In-sample vs out-of-sample comparison
- Strategy selection for live trading
- Parameter sets for production

**Time Estimate:** 3-4 hours (mostly compute time)

---

## Strategy Specifications

### 1. SwingTrend (Existing) ✅
**Type:** Pullback/Momentum
**Entry:** Uptrend + pullback to MA + bullish reversal
**Exit:** 2.5R target or trailing stop
**Best Regime:** Volatile trending (2023)

---

### 2. Breakout (To Implement)
**Type:** Trend Continuation/Momentum

**Entry Conditions:**
- Price breaks above 20-day high
- Volume > 1.5x average
- Price above 50-day MA (trend filter)
- ADX > 25 (strong trend)

**Position Sizing:**
- Same risk-based sizing (1% per trade)
- ATR-based stops

**Exit Rules:**
- Initial stop: 20-day low
- Target: 3R (higher than SwingTrend)
- Trailing stop: 2 ATR below highest high

**Expected Characteristics:**
- Active in strong trends (2020-2021, 2024)
- Fewer trades than SwingTrend
- Larger wins (catching bigger moves)
- Different timing (breakouts vs pullbacks)

---

### 3. Mean Reversion (To Implement)
**Type:** Oversold Bounce/Contrarian

**Entry Conditions:**
- RSI(14) < 30 (oversold)
- Price < Lower Bollinger Band (2 std)
- Price above 200-day MA (long-term uptrend filter)
- Bullish divergence (optional)

**Position Sizing:**
- Same 1% risk per trade
- Tighter stops (1 ATR vs 1.2 ATR)

**Exit Rules:**
- Quick exits: Target 1.5R or RSI > 70
- Time stop: 5 days maximum
- Trail to breakeven after 0.5R

**Expected Characteristics:**
- Active in choppy/ranging markets
- Higher win rate (60-70%)
- Smaller R-multiples (1-2R)
- Faster trades (2-5 day holds)

---

## Portfolio Construction Rules

### Capital Allocation
**Equal Allocation (Initial Approach):**
- Each strategy gets 1/3 of risk budget
- Max 5R total portfolio heat (1.67R per strategy)
- Rebalance if strategies differ significantly

**Dynamic Allocation (Future Enhancement):**
- Weight by recent performance
- Increase allocation to outperforming strategies
- Reduce allocation during strategy drawdowns

---

### Risk Management
**Per-Strategy Limits:**
- Max 2 positions per strategy
- Max 1.67R heat per strategy
- Strategy-level kill switches

**Portfolio-Level Limits:**
- Max 6 positions total (2 per strategy)
- Max 5R total portfolio heat (unchanged)
- Portfolio-level drawdown throttle (15%)
- Global kill switch at 20% drawdown

---

### Signal Priority (if capital constrained)
**Priority Order:**
1. Existing positions (always honor stops/targets)
2. Highest conviction signals (strength score)
3. Strategy diversification (prefer different strategies)
4. Symbol diversification (avoid clustering)

---

## Testing Strategy

### Unit Tests (Each Strategy)
- Signal generation logic
- Entry condition validation
- Stop/target calculation
- Edge cases (gaps, halts, etc.)
- **Target:** ~15 tests per strategy, >85% coverage

### Integration Tests (Multi-Strategy)
- Simultaneous signals
- Capital allocation
- Risk management across strategies
- Strategy metrics tracking
- **Target:** ~10 tests, critical paths

### Backtest Validation
- Each strategy individually (all periods)
- Combined portfolio (all periods)
- Walk-forward (2015-2025)
- **Target:** All periods profitable or understand why not

---

## Success Metrics

### Per-Strategy Targets (from thesis)
- **Win Rate:** 50-60% (mean reversion higher, breakout lower)
- **Expectancy:** >0.3R per trade
- **Sharpe Ratio:** >1.0 annualized
- **Max Drawdown:** <20%
- **Trade Frequency:** 10-30 trades/year/symbol

### Portfolio Targets
- **Combined Sharpe:** >1.5
- **Diversification Benefit:** Portfolio DD < max individual DD
- **Correlation:** <0.5 between strategies
- **Coverage:** Active in >80% of market conditions

### Walk-Forward Targets
- **Out-of-sample degradation:** <30%
- **Parameter stability:** Similar performance across windows
- **No overfitting:** Test results within 2 std of train

---

## Decision Points

### After Session 2 (Breakout Strategy)
**Evaluate:**
- Does Breakout fill gaps in SwingTrend coverage?
- Are trades uncorrelated?
- Is combined performance better?

**Decide:**
- Proceed with Mean Reversion (yes if breakout works)
- Adjust breakout parameters (if signals too rare/frequent)
- Consider different 2nd strategy (if breakout doesn't work)

---

### After Session 3 (Mean Reversion)
**Evaluate:**
- Do we have 3 uncorrelated strategies?
- Portfolio coverage across regimes?
- Combined performance acceptable?

**Decide:**
- Proceed to walk-forward (yes if all strategies viable)
- Drop weakest strategy (if one clearly fails)
- Add 4th strategy (if gaps remain)

---

### After Session 4 (Multi-Strategy Testing)
**Evaluate:**
- Infrastructure handles multiple strategies?
- Any bugs or edge cases?
- Risk management working correctly?

**Decide:**
- Proceed to walk-forward (yes if clean)
- Fix issues (if problems found)
- Refactor infrastructure (if needed)

---

### After Sessions 7-8 (Walk-Forward)
**Evaluate:**
- 10-year results acceptable?
- Parameters stable across time?
- Overfitting concerns?

**Decide:**
- **Ready for paper trading** (if results good)
- **More optimization needed** (if marginal)
- **Back to drawing board** (if poor)

---

## Risk & Contingencies

### Risk: Strategies Too Correlated
**Symptom:** All generate signals same time, similar performance
**Mitigation:**
- Choose more diverse entry logic
- Test correlation explicitly
- Consider sector-specific strategies

### Risk: Breakout Strategy Generates Too Many False Signals
**Symptom:** Low win rate (<40%), frequent whipsaws
**Mitigation:**
- Add volume filter
- Require stronger trend (ADX)
- Increase confirmation threshold

### Risk: Mean Reversion Catches Falling Knives
**Symptom:** Large losses, drawdowns exceed stops
**Mitigation:**
- Strengthen trend filter (200 MA)
- Require bullish divergence
- Tighter time stops

### Risk: Walk-Forward Shows Severe Degradation
**Symptom:** Test performance <<< train performance
**Mitigation:**
- Simplify strategies (fewer parameters)
- Longer train windows
- More robust parameter selection
- Accept lower returns for stability

---

## Expected Timeline

**Total:** 8 sessions (~18-24 hours)

| Session | Focus | Hours | Cumulative |
|---------|-------|-------|------------|
| 2 | Breakout strategy | 4-6 | 4-6 |
| 3 | Mean reversion strategy | 4-6 | 8-12 |
| 4 | Multi-strategy testing | 2-3 | 10-15 |
| 5-6 | Walk-forward framework | 4-6 | 14-21 |
| 7-8 | 10-year backtest | 3-4 | 17-25 |

**Target Completion:** 2-3 weeks (assuming 2-3 sessions/week)

---

## Deliverables

### Code
- `src/serenity/strategy/breakout.py` (~150 lines)
- `src/serenity/strategy/mean_reversion.py` (~150 lines)
- Tests for both strategies (~30 tests total)
- Walk-forward tests (~20 tests)

### Configuration
- `config/strategies/breakout.yaml`
- `config/strategies/mean_reversion.yaml`
- Walk-forward configs

### Results
- Individual strategy backtests (2015-2025)
- Combined portfolio backtest (2015-2025)
- Walk-forward analysis report
- Strategy correlation analysis
- Regime performance breakdown

### Documentation
- Strategy implementation notes
- Walk-forward methodology
- Results interpretation guide
- Parameter selection rationale

---

## Open to Suggestions

**User Note:** "Open to suggestions along the way if we need to make progress on different things."

**Flexibility Points:**
1. **Strategy Selection:** If Breakout doesn't work, try different 2nd strategy
2. **Order:** Can swap Session 2 & 3 if mean reversion seems better first
3. **Time Period:** Can test shorter period (2018-2025) if 2015 data has issues
4. **Testing:** Can add more validation if issues discovered
5. **Optimization:** Can pause for parameter tuning if needed

**Check-ins:**
- After each strategy implementation
- After multi-strategy testing
- Before long walk-forward run

---

**Status:** Plan approved, ready to begin Session 2 (Breakout strategy implementation)
