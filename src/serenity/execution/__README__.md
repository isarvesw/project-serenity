# Execution Module

**Purpose:** Broker integration for live and paper trading (reserved for future implementation)

---

## Current Status

**Empty directory — reserved for future use.**

This module will be implemented when the system progresses from Lab Validation (backtesting) to Paper Validation (paper trading) and Live Deployment.

---

## Planned Components (Future)

### broker_interface.py
Abstract `BrokerAdapter` interface that all broker implementations must follow:
- `submit_order(order)` → order_id
- `cancel_order(order_id)` → success/failure
- `get_order_status(order_id)` → OrderStatus
- `get_positions()` → list[Position]
- `get_account_balance()` → cash, equity

### alpaca_adapter.py
Alpaca broker implementation (planned first adapter):
- REST API calls to Alpaca
- WebSocket for real-time fills
- Order submission at market open (9:30 AM)
- Position tracking

### paper_trading.py
Paper trading simulator (uses Alpaca paper API):
- Simulated fills with realistic slippage
- No real money at risk
- Validates execution logic before live deployment

### ib_adapter.py (Future)
Interactive Brokers adapter (for Stage 2+):
- TWS/IB Gateway integration
- Options execution support

---

## Planned Architecture

### Two-Step Execution Model (from D-023)

**Night Scanner (4:30 PM):**
```python
# Generate signals after market close
signals = []
for strategy in strategies:
    signals.extend(strategy.compute_signals(data, today))

# Evaluate through risk engine
approved = []
for signal in signals:
    decision = risk_engine.evaluate(signal, portfolio_state)
    if decision.approved:
        approved.append((signal, decision))

# Save to database (pending_signals table)
db.save_pending_signals(approved)
```

**Morning Executor (9:25 AM):**
```python
# Load pending signals
pending = db.load_pending_signals()

# Corporate action checks (splits, dividends, halts)
pending = filter_corporate_actions(pending)

# Level 2 validation (gaps, price vs stop)
validated = []
for signal in pending:
    current_price = broker.get_quote(signal.symbol)
    if validate_entry(signal, current_price):
        validated.append(signal)

# Submit orders to broker
for signal in validated:
    order = create_market_order(signal)
    order_id = broker.submit_order(order)
    db.save_order_submission(signal, order_id)
```

---

## Integration Points

When implemented, this module will integrate with:

- **backtest/** — Shares order/fill models and position management logic
- **risk/** — Uses RiskEngine for position sizing
- **data/** — May fetch real-time quotes for validation
- **journal/** — Records actual fills to trade journal
- **config/** — Broker API keys, execution timing settings

---

## Configuration (Planned)

Future `config/execution.yaml`:

```yaml
execution:
  broker: "alpaca"              # alpaca | interactive_brokers
  mode: "paper"                 # paper | live

  timing:
    scanner_run_time: "16:30"   # After market close
    executor_run_time: "09:25"  # Before market open
    market_open: "09:30"

  alpaca:
    api_key_env: "ALPACA_API_KEY"
    api_secret_env: "ALPACA_API_SECRET"
    paper_url: "https://paper-api.alpaca.markets"
    live_url: "https://api.alpaca.markets"

  validation:
    max_gap_percent: 5.0        # Reject if gap > 5%
    check_corporate_actions: true
    max_price_deviation_percent: 2.0
```

---

## Implementation Timeline

**Phase 1 (Current):** Lab Validation (backtesting only) — execution module unused

**Phase 2:** Paper Validation
- Implement `broker_interface.py` (abstract interface)
- Implement `alpaca_adapter.py` (paper trading mode)
- Implement night scanner script
- Implement morning executor script
- Run paper trading for 3-6 months

**Phase 3:** Live Deployment
- Switch Alpaca adapter from paper → live mode
- Add additional broker adapters as needed
- Implement advanced execution (limit orders, bracket orders)

---

## Design Principles (When Implemented)

1. **Safety first** — All broker operations wrapped in try/catch, logged, audited
2. **Idempotent operations** — Re-running executor script is safe (no duplicate orders)
3. **Explicit state management** — Track signal → order → fill lifecycle in database
4. **Fail-safe defaults** — On error, halt execution and alert user (never "fire and forget")
5. **Clear separation** — Backtest simulator ≠ live execution (different code paths, no mixing)

---

## Related Modules

- **backtest/** — Shares models (Order, Position, Trade)
- **risk/** — Position sizing used by both backtest and live
- **data/** — May provide real-time quotes
- **journal/** — Records actual fills
- **config/** — Broker settings, API keys
