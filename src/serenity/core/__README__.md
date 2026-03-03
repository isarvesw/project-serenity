# Core Module

**Purpose:** Foundation layer — enums, models, events, and time utilities used throughout the system

---

## Components

**enums.py** (37 LOC) — Type-safe enumerations
- `Direction` — LONG, SHORT
- `ExitReason` — STOP_LOSS, TARGET, TRAILING_STOP, TIME_BASED
- `OrderType` — MARKET, LIMIT, STOP_MARKET
- `PositionStatus` — OPEN, CLOSED
- `SignalStrength` — WEAK, MODERATE, STRONG

**models.py** (70 LOC) — Frozen dataclasses (immutable after creation)
- `Bar` — OHLCV data + date + symbol
- `Signal` — Strategy output (symbol, direction, entry, stop, target, strength)
- `Position` — Open position state (entry, shares, current price, unrealized P&L)
- `Trade` — Closed trade record (entry/exit, R profit, holding period)
- `Order` — Pending order to be filled (signal + calculated shares)

**events.py** (31 LOC) — Event types for backtest loop
- `MarketEvent` — Timestamped market data update
- `SignalEvent` — Strategy generated a signal
- `OrderEvent` — Order created/submitted
- `FillEvent` — Order filled at market

**time_utils.py** (125 LOC) — US market calendar utilities
- `is_trading_day()` — NYSE/NASDAQ holiday calendar
- `get_trading_days()` — Generate trading day range
- `next_trading_day()`, `previous_trading_day()` — Calendar navigation

---

## Configuration

No external configuration — this is pure infrastructure.

---

## Tests

See: `tests/core/`
- Minimal testing (enums/models are straightforward)
- `time_utils.py` has logic tests (holiday calendar validation)

---

## Usage

```python
from serenity.core.models import Signal, Position, Trade
from serenity.core.enums import Direction, ExitReason
from serenity.core.time_utils import get_trading_days

# Create a signal
signal = Signal(
    symbol="AAPL",
    strategy="pullback",
    direction=Direction.LONG,
    entry_price=150.0,
    stop_price=145.0,
    target_price=160.0,
    signal_date=date(2024, 1, 15),
    strength=SignalStrength.STRONG
)

# Get trading days
days = get_trading_days(start=date(2024, 1, 1), end=date(2024, 12, 31))
```

---

## Architecture

**Design principle:** All models are **frozen (immutable) dataclasses**. Trade objects don't mutate after creation — each state change produces a new object. This prevents bugs from unexpected mutations during backtest execution.

**Dependency tree:** Everything else in the system imports from `core/`. This module has zero internal dependencies (except standard library).

---

## Related Modules

- **strategies/** — Strategies emit `Signal` objects
- **risk/** — Converts `Signal` → `Order` with position sizing
- **backtest/** — Fills `Order` → creates `Position` → closes to `Trade`
- **data/** — Provides `Bar` data to strategies
