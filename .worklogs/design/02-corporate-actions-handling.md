# Corporate Actions Handling (Splits, Mergers, Spin-offs)

**Created:** 2026-03-02
**Status:** Design specification (not yet implemented)
**Context:** How does the system handle stock splits, mergers, spin-offs, and other corporate actions? Different handling for backtesting (historical) vs live trading (real-time).

---

## The Two Scenarios

### Scenario 1: Backtesting (Adjusted Prices — Automatic)

When you download historical data from yfinance **today**, you get prices that are **already adjusted** for all past splits:

```
Download AAPL data today (March 2026):

Pre-split (2020-08-27):  $125.00  ← Already divided by 4 retroactively
Post-split (2020-08-28): $125.50  ← Continuous, no discontinuity
Years earlier (2010):    $25.00   ← Also divided by 4 retroactively
```

**Why this works:**
- The split already happened in the past
- yfinance retroactively adjusted all historical prices
- Your backtest sees smooth, continuous data
- No "$500 → $125" jump in the data

**Critical:** Always use `adjusted_close` column (not `close`) for signals and indicators.

### Scenario 2: Live Trading (Real-Time Splits — Manual Handling Required)

```
Day 1 (today, 4:30 PM):
  - Stock A = $100
  - Signal generated: Buy at $98 (or market order for tomorrow)
  - Signal saved to database

Day 2 (tomorrow, 9:30 AM):
  - Stock A splits 2-for-1 overnight
  - Opens at $50 (post-split)
  - Your signal still says "buy at $98"
  - Problem: Trying to buy a $50 stock for $98!
```

**This is a real problem.** Splits happen in real-time, and your signal price is suddenly wrong.

---

## Live Trading Protections (Four Layers)

### Protection 1: Broker Auto-Adjusts Orders (Unreliable)

Some brokers automatically adjust pending orders:

```
Before split (Day 1):
  - Pending limit order: Buy 100 shares at $400

Split happens (2-for-1):
  - Broker adjusts: Buy 200 shares at $200
```

**Why this isn't enough:**
- Not all brokers do this (Alpaca does, not all do)
- Time window where order is wrong (overnight)
- Complex splits (3-for-2, reverse) are error-prone
- **Can't rely on broker to handle this**

### Protection 2: Entry Validation (Catches Large Price Moves)

**Our two-step execution model provides this:**

```python
# Night (4:30 PM): Generate signal
signal = Signal(symbol='AAPL', entry=400, stop=380)
db.save_pending_signal(signal)

# Morning (9:25 AM): Before executing
current_price = broker.get_quote('AAPL')  # Returns $200 (post-split)

# Validation catches the 50% gap:
if abs(current_price - signal.entry) / signal.entry > 0.03:  # 50% deviation!
    cancel_signal(reason="Price diverged >3% (possible split/merger)")
    logger.warning(f"{signal.symbol}: Large gap detected - check for corporate action")
```

**How it protects:**
- Expected: $400
- Actual: $200
- 50% deviation triggers cancellation
- Signal never executes (protection successful)

**Limitation:** Only catches splits AFTER they happen. Doesn't prevent the signal from being generated.

### Protection 3: Corporate Action Checks (Critical for Live)

**Before market open, explicitly check for corporate actions:**

```python
# scripts/paper_run_executor.py (at 9:00 AM, before open)

for signal in pending_signals:
    # Check broker's corporate actions feed
    actions = broker.get_corporate_actions(
        symbol=signal.symbol,
        start_date=yesterday,
        end_date=today
    )

    if actions:
        logger.warning(f"{signal.symbol}: Corporate action detected")
        for action in actions:
            logger.warning(f"  Type: {action.type}, Ratio: {action.ratio}, Ex-date: {action.ex_date}")

        cancel_signal(signal, reason=f"Corporate action: {action.type}")
```

**Corporate action types to check:**
- **SPLIT:** Stock split (e.g., 2-for-1, 3-for-2, reverse split)
- **DIVIDEND:** Cash or stock dividend (adjusts price)
- **MERGER:** Company being acquired or merged
- **SPINOFF:** Parent company spinning off subsidiary
- **SYMBOL_CHANGE:** Ticker symbol changed (rare)

**Data sources:**
| Provider | API Endpoint | Cost |
|----------|-------------|------|
| **Alpaca** | `/v2/corporate_actions` | Free (with account) |
| **Alpha Vantage** | `CORPORATE_ACTIONS` | Free tier available |
| **IEX Cloud** | `/stock/{symbol}/corporate-actions` | Paid |
| **Polygon.io** | `/v3/reference/splits` | Paid |

**Example response (Alpaca):**
```json
{
  "id": "12345",
  "corporate_action_id": "AAPL_SPLIT_20260302",
  "symbol": "AAPL",
  "type": "SPLIT",
  "ratio": 2.0,
  "ex_date": "2026-03-02",
  "record_date": "2026-03-01",
  "pay_date": null
}
```

**When to check:**
- **9:00 AM daily** (before market open, before executing signals)
- **After-hours** (some brokers announce splits after market close)

### Protection 4: Universe Filtering (Avoid Split-Prone Stocks)

**In universe builder or compliance layer:**

```yaml
# config/compliance.yaml or universes/*.yaml
exclude_conditions:
  recent_split_days: 90          # Don't trade stocks that split in last 90 days
  recent_ipo_days: 180           # Don't trade recent IPOs (volatile corporate actions)
  market_cap_min: 10_000_000_000 # Only trade large-caps (split less frequently)
```

**Why:**
- Large-cap S&P 500 stocks rarely split (AAPL, GOOGL, AMZN split once every 5-10 years)
- Small-caps and penny stocks split frequently
- Recent IPOs have higher corporate action risk (symbol changes, secondary offerings, etc.)

**Implementation:**
```python
# In UniverseBuilder or compliance layer
def should_exclude_symbol(symbol):
    recent_actions = broker.get_corporate_actions(
        symbol=symbol,
        start_date=today - 90_days,
        end_date=today
    )

    if any(action.type == 'SPLIT' for action in recent_actions):
        return True, "Split in last 90 days"

    return False, ""
```

---

## What Happens If We Miss a Split?

**Worst case: Validation doesn't catch it, order executes at wrong price.**

### Example: Under-allocation

```
Day 1:
  - Signal: Buy 100 shares AAPL at $400, stop=$380
  - Risk: $400 - $380 = $20/share
  - Total risk: 100 × $20 = $2,000 (2% of $100k account)

Day 2 (split happens 2-for-1):
  - Market price: $200 (post-split)
  - Your order executes: Buy 100 shares at $200
  - Total cost: $20,000 (expected: $40,000)
  - Risk per share: $200 - $380 = -$180 (INVALID — stop is now above entry!)

Result: Position size is 50% of intended (under-allocated)
```

**Detection after fill:**
```python
# After order fills, verify position sizing
expected_risk_per_share = signal.entry - signal.stop  # $400 - $380 = $20
actual_risk_per_share = fill_price - signal.stop      # $200 - $380 = -$180

if actual_risk_per_share <= 0:
    alert("CRITICAL: Stop is above entry price - possible split/merger")
    close_position_immediately()

if abs(actual_risk_per_share - expected_risk_per_share) > expected_risk_per_share * 0.2:
    alert(f"Position risk deviation >20% - check for corporate action")
```

**Impact:**
- Not catastrophic (you don't lose money immediately)
- But position sizing is wrong (half the intended R)
- Stop placement is invalid (needs adjustment)

---

## Quarterly Data Refresh (For Backtesting)

Even though yfinance provides adjusted prices, you need to **refresh quarterly** to get the latest adjustments:

```
Download AAPL data on Jan 1, 2026:
  - Historical prices adjusted for splits up to Jan 1, 2026

AAPL splits 2-for-1 on March 1, 2026

Your local data (downloaded Jan 1):
  - Still shows pre-split adjusted prices
  - Missing the March 1 adjustment

Re-download on April 1, 2026:
  - Now includes March 1 split adjustment
  - All historical prices divided by 2 retroactively
```

**Why quarterly refresh:**
- Captures splits that happened since last download
- Ensures backtest uses current adjusted prices
- Aligns with corporate action frequency (most large-caps split <1x per year)

**Implementation:**
```python
# Track last bulk refresh date in metadata
db.save_metadata('last_bulk_refresh', '2026-01-01')

# Check staleness
last_refresh = db.get_metadata('last_bulk_refresh')
if (today - last_refresh).days > 90:  # 90 days = quarterly
    logger.warning("Data is >90 days old - consider bulk refresh for split adjustments")
```

---

## Summary: Adjusted Prices vs Live Splits

| Context | How Splits Are Handled | Required Action |
|---------|------------------------|-----------------|
| **Backtesting (historical)** | yfinance provides adjusted prices — all past splits already baked in | Use `adjusted_close` column, refresh data quarterly |
| **Live Trading (real-time)** | Splits happen overnight, signal price suddenly wrong | Active corporate action checks + entry validation |

---

## Stage 1 (Lab Only) — No Active Handling Needed

**What we have:**
- Backtesting only (no live trading)
- Data downloaded with adjusted prices
- All past splits already reflected

**What we need:**
1. ✅ Use `adjusted_close` column (already done in archived strategies)
2. ✅ Quarterly data refresh (D-017 already logged)
3. ❌ No corporate action checks needed (not trading live)

**Good enough for Lab validation.**

---

## Stage 2+ (Paper/Live) — Active Handling Required

**Before Paper Trading, implement:**

### 1. Corporate Action Checker Module

**New module:** `src/serenity/system/corporate_actions.py`

```python
class CorporateActionChecker:
    def __init__(self, broker):
        self.broker = broker

    def check_pending_signals(self, signals: list[Signal]) -> list[tuple[Signal, str]]:
        """Check if any pending signals have corporate actions.

        Returns: List of (signal, action_type) for signals with actions
        """
        flagged = []
        for signal in signals:
            actions = self.broker.get_corporate_actions(
                symbol=signal.symbol,
                start_date=yesterday,
                end_date=today
            )
            if actions:
                flagged.append((signal, actions[0].type))

        return flagged
```

### 2. Morning Executor Integration

**In `scripts/paper_run_executor.py`:**

```python
# 9:00 AM: Check corporate actions
checker = CorporateActionChecker(broker)
flagged = checker.check_pending_signals(pending_signals)

for signal, action_type in flagged:
    logger.warning(f"{signal.symbol}: {action_type} detected - canceling signal")
    db.mark_cancelled(signal, reason=f"Corporate action: {action_type}")

# Remove flagged signals from pending
pending_signals = [s for s in pending_signals if s not in [f[0] for f in flagged]]
```

### 3. Post-Fill Validation

**After orders fill:**

```python
for fill in fills:
    signal = db.get_signal(fill.signal_id)

    # Check risk per share
    expected_risk = signal.entry - signal.stop
    actual_risk = fill.price - signal.stop

    if actual_risk <= 0:
        logger.critical(f"{signal.symbol}: Stop above entry after fill - CLOSE IMMEDIATELY")
        broker.close_position(signal.symbol)
        alert_user(f"Emergency close: {signal.symbol} - possible split")

    elif abs(actual_risk - expected_risk) / expected_risk > 0.2:
        logger.error(f"{signal.symbol}: Risk deviation >20% - check for corporate action")
```

### 4. Universe Filter Extension

**Add to `UniverseBuilder`:**

```python
def filter_recent_corporate_actions(self, symbols: list[str]) -> list[str]:
    """Exclude symbols with splits in last 90 days."""
    filtered = []
    for symbol in symbols:
        actions = broker.get_corporate_actions(
            symbol=symbol,
            start_date=today - 90_days,
            end_date=today
        )
        if not any(a.type == 'SPLIT' for a in actions):
            filtered.append(symbol)

    return filtered
```

---

## Implementation Priority

| Priority | Feature | When Needed |
|----------|---------|-------------|
| **P0** | Use adjusted_close in strategies | ✅ Done (already in archived strategies) |
| **P0** | Quarterly data refresh tracking | ✅ Logged (D-017) |
| **P1** | Corporate action checker module | Before Paper Trading |
| **P1** | Morning executor CA checks | Before Paper Trading |
| **P2** | Post-fill validation | Before Paper Trading |
| **P3** | Universe filter (recent splits) | Before Live Trading (nice-to-have) |

---

## Related Decisions

- D-017: Data refresh strategy (quarterly refresh for split adjustments)
- D-023: Two-step execution model (morning validation catches splits via price deviation)
- D-025: Corporate action handling (see decisions log)
