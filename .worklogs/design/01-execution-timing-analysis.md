# Execution Timing Analysis

**Created:** 2026-03-02
**Status:** Design exploration (not yet implemented)
**Context:** When should orders be executed? At open (9:30 AM), mid-morning (10:00 AM), or later? What are the trade-offs?

---

## The Core Question

Signals are generated at **yesterday's close (4:00 PM)** based on end-of-day data. When should we execute?

| Execution Time | Time Since Signal | Pros | Cons |
|---------------|-------------------|------|------|
| **9:30 AM (open)** | 17.5 hours | Matches backtest model, minimal drift, highest liquidity | Opening volatility, wider spreads |
| **10:00 AM (settled)** | 18 hours | Volatility settled, tighter spreads | Price may have moved, doesn't match backtest |
| **12:00 PM (mid-day)** | 20 hours | Very calm, tight spreads | Significant drift, morning trend may invalidate signal |
| **VWAP/TWAP (all day)** | 17-24 hours | Best average price, low market impact | Complex, needs algo execution, overkill for small orders |

---

## The Fundamental Constraint: Signal-to-Execution Drift

The longer you wait between signal generation and execution, the more conditions can change:

```
4:00 PM (Day 1): Signal generated
  - Price structure looks good
  - Indicators aligned
  - Volume confirmed
  ↓ (17.5 hours pass)
9:30 AM (Day 2): Execute at open
  - Overnight news? (check)
  - Pre-market gap? (validate)
  - If conditions still valid → execute
  ↓ (30 more minutes)
10:00 AM: Execute mid-morning
  - + First 30 min price action
  - Setup might be gone (price ran up 3%)
  - Or setup invalidated (price dropped below stop)
```

**Key insight:** The longer you wait, the more likely the conditions that triggered the signal have changed.

---

## Backtest Alignment is Critical

Your backtest models:
```
Day 1 close: Signal generated (close price = $100)
Day 2 open: Order filled (open price + slippage = $100.50)
```

If you execute at a different time, you introduce **systematic bias**:

| Backtest Model | Reality | Result |
|---------------|---------|--------|
| Next-bar open ($100.50) | Execute at open ($100.50) | ✅ Aligned |
| Next-bar open ($100.50) | Execute at 10:00 AM ($102) | ❌ Live underperforms backtest |
| Next-bar open + 30min ($102) | Execute at 10:00 AM ($102) | ✅ Aligned (but need to re-backtest) |

**Rule:** Execution timing must match backtest timing, otherwise your live results will systematically differ from backtest expectations.

---

## When Waiting Helps vs Hurts

### Waiting HELPS when:
1. Trading illiquid small-caps (opening imbalances are severe)
2. Holding period is weeks/months (entry slippage matters less)
3. Data shows 10:00 AM consistently yields better fills than 9:30 AM

### Waiting HURTS when:
1. Signal captures a short-term setup (e.g., "oversold bounce at support")
2. Stop is tight (1-2% ATR) — price might hit stop before you enter
3. Trading liquid large-caps where opening volatility is just noise

---

## Industry Standard: Execute at Open (9:30 AM)

**Why most systematic swing traders execute 9:30-9:35 AM:**

1. **Matches backtest model** — next-bar open is the standard assumption
2. **Minimal drift** — closest time to signal generation (17.5 hours)
3. **Highest liquidity** — opening auction has the most volume (easiest fills)
4. **Simplicity** — one-step process, no intraday monitoring
5. **Slippage already modeled** — backtest accounts for opening volatility

**The volatility concern:**
- Yes, opening is chaotic (9:30-10:00 AM = highest volatility)
- But your backtest's slippage model (fixed $0.02/share or 0.5%) already accounts for this
- If opening slippage is WORSE than backtest slippage, you'll discover this in Paper Trading

---

## Alternative Models (When to Consider)

### Option A: Execute at 10:00 AM "Settled Open"

**When:** Opening volatility is proven (via data) to consistently hurt fills

**Process:**
1. Generate signals at 4:30 PM (unchanged)
2. Wait until 10:00 AM next day
3. Re-validate signals (check if conditions still hold)
4. Execute market orders at 10:00 AM

**Requirements:**
- Must re-backtest with "open + 30 min" execution model
- Track slippage: Does 10:00 AM actually improve fills?
- Accept risk: Price may have moved away from entry by 10:00 AM

### Option B: Limit Orders with Patience

**When:** Willing to miss some trades for better average price

**Process:**
1. Generate signals at 4:30 PM
2. Submit limit orders at 9:30 AM (entry ± 1% tolerance)
3. Let order sit all day (good-til-canceled or day order)
4. Might fill at 10:00 AM, 2:00 PM, or not at all

**Trade-offs:**
- Pro: Better average fill prices (avoid paying the spread)
- Pro: No opening volatility exposure
- Con: 20-30% non-fill rate (miss trades when price runs away)
- Con: Backtest needs "limit order fill model" (complex)

### Option C: Symbol-Specific Timing

**When:** Portfolio has both liquid large-caps and illiquid small-caps

**Process:**
- Large-caps (AAPL, MSFT, QQQ): Execute at 9:30 AM (spreads tight, volatility tolerable)
- Small-caps (<$5B market cap): Execute at 10:00 AM or use limit orders

**Complexity:** Need to track symbol liquidity, dual execution paths

### Option D: VWAP/TWAP Algo Execution

**When:** Order size >10,000 shares (would move the market)

**Process:**
- Slice order into 20-50 chunks
- Execute small pieces every 5-10 minutes across the day
- Goal: Match average price of the day

**Reality:** Overkill for retail swing trading (100-500 share orders). Only needed for institutional size.

---

## Recommendation for Stage 1

**Start with 9:30 AM execution (industry standard):**

### Why:
1. Matches backtest assumptions (next-bar open)
2. Simplest to implement (one-step process)
3. Minimal drift from signal generation
4. Standard practice for systematic swing strategies

### Track execution quality:
```python
# Log every fill
execution_log = {
    'signal_entry': 150.00,      # Expected entry from signal
    'actual_fill': 150.75,       # Actual fill price
    'slippage_dollars': 0.75,
    'slippage_percent': 0.5,
    'fill_time': '9:30:15',
    'symbol': 'AAPL'
}
```

### After 50+ trades, analyze:
- Average slippage by time-of-day (9:30 vs 10:00 vs 11:00)
- Average slippage by symbol liquidity (large-cap vs mid-cap)
- Worst slippage events (what caused them?)

**If data shows 9:30 AM is consistently worse:**
- Switch to 10:00 AM execution
- Re-run ALL backtests with 10:00 AM model
- Verify strategy still works with delayed execution

**If data shows 9:30 AM is fine:**
- Keep it, don't over-optimize

---

## Gap Protection (Critical Regardless of Timing)

Whether you execute at 9:30 or 10:00 AM, you need **entry validation**:

```python
# Before executing ANY order (9:30 AM or later):
signal = yesterday_signals['AAPL']  # Entry=150, stop=145
current_price = broker.get_quote('AAPL')

# Validation rules:
if current_price <= signal.stop:
    cancel_order(reason="Price below stop - trade invalidated")

elif abs(current_price - signal.entry) / signal.entry > 0.03:  # 3% gap
    cancel_order(reason="Gap >3%, conditions changed")

else:
    execute_order()  # Within tolerance, proceed
```

This protects against overnight gaps regardless of when you execute.

---

## Summary Table

| Execution Time | Best For | Complexity | Backtest Impact |
|---------------|---------|------------|-----------------|
| **9:30 AM** | Liquid large-caps, standard swing strategies | Low | Matches standard model |
| **10:00 AM** | Illiquid stocks, if data proves opening hurts | Medium | Must re-backtest |
| **Limit orders** | Patient traders, willing to miss trades | Medium | Need limit-fill model |
| **VWAP/TWAP** | Large orders (10k+ shares) | High | Complex fill model |

---

## Decision

See D-023 in decisions log for the final execution model chosen.
