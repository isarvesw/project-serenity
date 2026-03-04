# Pullback Strategy

**Strategy Type:** Swing Trend Continuation
**Time Horizon:** 3-10 days
**Market Bias:** Long-only (initial implementation)
**Status:** 🚧 DRAFT - In Design Phase

---

## Executive Summary

The Pullback strategy captures continuation moves inside established trends by entering on temporary mean-reversion pullbacks. It waits for strong trending stocks to pull back to support levels, then enters when momentum resumes.

**Core Thesis:**
- Strong trends persist
- Healthy trends pull back to moving averages
- Mean-reversion entries in trending markets offer better R:R than breakout entries
- Momentum confirmation reduces false entries in weak trends

**Target Profile:**
- Win Rate: 50-60%
- Average R: 2-3R
- Expectancy: 1.0-1.5R
- Max Heat: 5R (max 5 concurrent positions)

---

## Strategy Versions

This strategy has two documented variants. We'll implement the **Minimal Version** first for faster validation, then optionally add sophistication.

### Version 1: Minimal (Recommended for Phase 1)

**Pros:**
- Fewer parameters = less curve fitting
- Faster to backtest and validate
- Pure price action, no indicator lag
- Easier to debug and understand

**Cons:**
- Less nuanced entries
- May generate more false signals in choppy markets

### Version 2: Indicator-Enhanced

**Pros:**
- RSI filter reduces entries in weak pullbacks
- ADX filter reduces entries in range-bound markets
- Better signal quality (fewer whipsaws)

**Cons:**
- More parameters to tune
- Indicator lag may miss early entries
- Higher complexity = harder to maintain

**Decision:** Start with **Minimal Version**, add indicators only if needed based on backtest results.

---

## Universe Definition

### Minimal Version
```yaml
market_cap_min: 2_000_000_000  # $2B minimum
avg_volume_min: 1_000_000      # 1M shares/day
price_min: 10.0                # $10 minimum
price_max: null                # No upper limit
rebalance_frequency: monthly
```

**Target Size:** ~100-200 stocks (liquid large/mid caps)

**Optional Filters (for later):**
- Relative strength > SPY (stocks outperforming index)
- Sector diversification limits
- Exclude stocks in earnings week

---

## Setup Logic (Trend Filter)

### Minimal Version
```python
# Stock must be in an uptrend
price > ma_100
ma_100_slope > 0  # Rising 100-day MA
```

### Enhanced Version (Optional)
```python
# Additional trend strength filter
price > ma_50
ma_50 > ma_100  # 50 MA above 100 MA (strong trend)
adx > 20        # Trending, not chopping
```

**Rationale:**
- 100-day MA represents long-term trend
- Rising MA ensures trend is intact, not rolling over
- ADX filter (optional) reduces entries during consolidations

---

## Entry Logic

### Minimal Version
```python
# 1. Trend filter (from Setup)
price > ma_100 and ma_100_slope > 0

# 2. Pullback condition (either/or):
consecutive_down_days >= 3 and consecutive_down_days <= 7
OR
pullback_from_20d_high >= 0.03 and pullback_from_20d_high <= 0.08

# 3. Entry trigger:
close > prior_day_high  # Break of prior day high (momentum confirmation)
```

**Parameters:**
- `min_down_days`: 3
- `max_down_days`: 7
- `min_pullback_pct`: 0.03 (3%)
- `max_pullback_pct`: 0.08 (8%)

### Enhanced Version (Optional)
```python
# 1. Trend filter
price > ma_50
ma_50_slope > 0
adx > 20  # Optional

# 2. Pullback to support
close <= ma_20  # Price at or below 20 MA
rsi >= 40 and rsi <= 50  # Not oversold, but weakening

# 3. Entry trigger (either/or):
bullish_reversal_candle()  # e.g., hammer, engulfing
OR
close > prior_day_high  # Momentum confirmation
```

**Bullish Reversal Candle Examples:**
- Hammer: Small body, long lower wick (2x body), closes in upper half
- Bullish engulfing: Green candle fully engulfs prior red candle
- Morning star: Three-candle reversal pattern

---

## Stop Loss Logic

### Minimal Version
```python
# Fixed stop below pullback low
stop_price = pullback_low - (atr * 0.2)  # Small buffer below low
```

### Enhanced Version (Optional)
```python
# ATR-based stop (more adaptive)
stop_price = entry_price - (atr * 1.2)
```

**Comparison:**

| Method | Pros | Cons |
|--------|------|------|
| Pullback Low | Respects structure, tighter stop | Less adaptive to volatility |
| ATR-based | Volatility-adjusted, consistent R | May be too wide/tight vs structure |

**Recommendation:** Start with pullback low (simpler, structure-based). Switch to ATR if stops are too tight/wide.

---

## Exit Logic

### Primary Target
```python
# Fixed R-multiple target
target_price = entry_price + (risk_per_share * target_r)
```

**Parameters:**
- `target_r`: 2.5 (configurable 2.0-3.0)

### Trailing Stop (After Target Hit)

**Option A: Higher-Low Trail**
```python
# Trail below most recent higher swing low
# Update stop each time price makes a higher low
```

**Option B: ATR Trail**
```python
# Trail 1 ATR below highest high since entry
trailing_stop = highest_high_since_entry - (atr * 1.0)
```

### Time-Based Exit (Optional)
```python
# Exit if position open > max_hold_days
if holding_days > max_hold_days:
    exit_at_market()
```

**Parameters:**
- `max_hold_days`: 15 (exits stalled positions)

---

## Risk Management

### Position Sizing
```python
# Fixed 1% risk per trade
risk_amount = account_equity * 0.01
shares = risk_amount / (entry_price - stop_price)
```

### Heat Management
```python
# Maximum concurrent risk
max_heat = 5.0  # 5R total
max_positions = 5
```

### Drawdown Throttle
```python
if drawdown > 0.10:  # 10% drawdown
    risk_per_trade = 0.005  # Reduce to 0.5%

if drawdown > 0.15:  # 15% drawdown
    pause_new_entries = True
```

---

## Expected Performance Profile

### Backtest Expectations (Conservative)

| Metric | Target Range |
|--------|--------------|
| Win Rate | 50-60% |
| Avg Win | 2.0-3.0R |
| Avg Loss | -0.9R to -1.0R |
| Expectancy | 1.0-1.5R |
| Profit Factor | 2.0-3.0 |
| Max Drawdown | 10-15% |
| Trades/Year | 50-100 (depends on universe size) |

### Market Regime Performance

| Regime | Expected Performance |
|--------|---------------------|
| **Bull Trend** | ✅ Excellent (many setups, high win rate) |
| **Sideways Chop** | ⚠️ Poor (whipsaws, false breakouts) |
| **Bear Trend** | ⛔ Disabled (long-only, no setups) |
| **High Volatility** | ⚠️ Mixed (wider stops, fewer setups) |

---

## Failure Modes & Mitigations

### 1. Extended Sideways Market
**Symptom:** Many losing trades, low win rate
**Cause:** Stocks not trending, pullbacks don't resume
**Mitigation:**
- Add ADX filter (ADX > 20)
- Tighten pullback criteria (fewer deep pullbacks)
- Increase universe quality (stronger relative strength stocks)

### 2. Late-Cycle Reversals
**Symptom:** Pullbacks turn into full reversals
**Cause:** Trend exhaustion, distribution
**Mitigation:**
- Monitor broader market regime (SPY trend)
- Avoid parabolic stocks (recent 52-week highs)
- Reduce position size in extended trends

### 3. Overnight Gaps Against Position
**Symptom:** Gap down below stop, larger than 1R loss
**Cause:** News, earnings, market shock
**Mitigation:**
- Avoid earnings week (filter in universe)
- Avoid positions ahead of Fed announcements
- Portfolio heat limit caps total risk

### 4. Whipsaws in Choppy Markets
**Symptom:** Entry triggered, immediately stopped out
**Cause:** No real trend, noise
**Mitigation:**
- ADX filter (trending vs chopping)
- Require wider pullback range (avoid micro pullbacks)
- Pause strategy during high VIX regimes

---

## Parameter Selection Philosophy

### Core Parameters (Minimal Version)

| Parameter | Default | Range | Tuning Risk |
|-----------|---------|-------|-------------|
| `ma_period` | 100 | 50-200 | Low (standard lookback) |
| `min_down_days` | 3 | 2-5 | Medium (affects entry frequency) |
| `max_down_days` | 7 | 5-10 | Medium (affects entry frequency) |
| `min_pullback_pct` | 3% | 2-5% | Medium |
| `max_pullback_pct` | 8% | 5-12% | Medium |
| `target_r` | 2.5 | 2.0-3.0 | Low (affects R profile) |
| `max_hold_days` | 15 | 10-20 | Low (safety exit) |

### Parameter Stability Requirements
- Must work across ±20% parameter variation
- Must work in multiple market regimes (2020, 2022, 2023, 2024)
- Must not degrade >30% in OOS testing

---

## Implementation Checklist

### Phase 1: Minimal Version
- [ ] Implement `PullbackStrategy` class
- [ ] Implement MA calculation (100-day, 20-day)
- [ ] Implement pullback detection (down days OR % from high)
- [ ] Implement entry trigger (break of prior day high)
- [ ] Implement stop logic (below pullback low)
- [ ] Implement exit logic (2.5R target)
- [ ] Create config file (`src/serenity/domain/strategies/pullback/pullback_v*.yaml`)
- [ ] Write unit tests (setup detection, entry logic, stop placement)
- [ ] Backtest on 2020-2024 data
- [ ] Walk-forward validation (IS/OOS)
- [ ] Parameter robustness testing

### Phase 2: Enhancements (Optional)
- [ ] Add RSI filter
- [ ] Add ADX filter
- [ ] Implement trailing stop logic
- [ ] Add bullish reversal candle detection
- [ ] Add relative strength filter
- [ ] Compare minimal vs enhanced performance

### Phase 3: Production Readiness
- [ ] Paper trading validation (30+ trades)
- [ ] Trade journal integration
- [ ] Signal prioritization (if >5 signals same day)
- [ ] Monitoring dashboard
- [ ] Alert system

---

## Backtest Design

### Data Requirements
- OHLCV daily data: 2020-01-01 to 2024-12-31 (5 years)
- Adjusted for splits/dividends
- Survivorship bias handling (optional for Phase 1)

### Walk-Forward Windows
- IS window: 180 days
- OOS window: 60 days
- Step: 60 days
- Total windows: ~18

### Success Criteria
- OOS expectancy > 0.8R
- OOS win rate > 45%
- Degradation ratio > 0.7 (OOS/IS)
- All OOS windows positive expectancy

---

## References

**Deep-Dive Documents:**
- `docs/ai-chats/deep-dives/strategies.md` — Engine 1: Swing Trend Continuation
- `docs/ai-chats/deep-dives/strategies-2.md` — Minimal Pullback Engine

**Thesis Alignment:**
- `docs/thesis/03_STRATEGY_FRAMEWORK.md` — Entry/Exit logic, boundary test
- `docs/thesis/04_RISK_MANAGEMENT.md` — Position sizing, heat management
- `docs/thesis/07_VALIDATION_DEPLOYMENT.md` — Walk-forward, parameter robustness

**Decision Log:**
- D-027: Strategy directory structure (hybrid subdirectories)

---

## Development Notes

**Next Steps:**
1. Review and approve this draft
2. Create initial `src/serenity/domain/strategies/pullback/pullback_v*.yaml`
3. Implement `PullbackStrategy` class skeleton
4. Implement indicator calculations (MA, ATR)
5. Implement entry logic
6. Write unit tests
7. Run first backtest

**Open Questions:**
- [ ] Should we start with minimal or enhanced version? 
Implement the logic to handle both versions that can be controlled by passing a mode argument. Variants will be maintained in config file. Let's not call it version though, since we need to use that term while tuning the params for each variation. Push back if there is any flaw in this. Also, suggest naming convention for keeping multiple variants. 
- [ ] What universe size (100, 200, 500 stocks)?
Should we set a size limit, The universe filter should take care of it, right?
- [ ] Should we include shorts for bear markets in Phase 1?
No shorts in this phase.
- [ ] ATR-based vs structure-based stops?
Logic should support both through arguments
- [ ] Trailing stop implementation (higher-low vs ATR)?
Logic should support both through arguments


**Author:** Claude Sonnet 4.5
**Created:** 2026-03-02
**Status:** Draft - Awaiting Review
