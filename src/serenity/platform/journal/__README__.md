# Journal Module

**Purpose:** Trade journaling — buffer and persist closed trades to SQLite database

---

## Components

**journal.py** (68 LOC) — Trade journal with in-memory buffering
- `record_trade()` — Add trade to in-memory buffer
- `flush()` — Write buffered trades to SQLite via DataStore
- Thin wrapper around `DataStore.save_trades()`

---

## Configuration

No external configuration — uses DataStore's SQLite connection.

---

## Tests

See: `tests/journal/test_journal.py` (21 tests, 100% coverage)

---

## Usage

```python
from serenity.journal.journal import TradeJournal
from serenity.data.storage import DataStore
from serenity.core.models import Trade
from pathlib import Path

# Initialize
store = DataStore(data_dir=Path("data"))
journal = TradeJournal(store)

# Record trades as they close
trade = Trade(
    trade_id="abc123",
    symbol="AAPL",
    strategy="pullback",
    direction=Direction.LONG,
    entry_date=date(2024, 1, 15),
    entry_price=150.0,
    shares=100,
    exit_date=date(2024, 1, 25),
    exit_price=155.0,
    exit_reason=ExitReason.TARGET,
    profit_loss=500.0,
    profit_loss_pct=3.33,
    r_profit=2.5,
    holding_days=10
)

journal.record_trade(trade)

# Flush to database
journal.flush()  # Writes all buffered trades to SQLite
```

---

## Architecture

### Data Flow

```
Backtest Engine
  │
  ├─ Position closes → Trade object
  │
  ↓
TradeJournal.record_trade(trade)
  │
  ├─ Append to in-memory buffer
  │
  ↓
TradeJournal.flush()
  │
  ├─ DataStore.save_trades(trades)
  │
  ↓
SQLite: trades table
```

### Why Buffer?

**Performance:** Writing to SQLite on every trade close is slow (disk I/O). Buffering in memory and flushing in batches is much faster.

**Usage pattern:**
- During backtest: `record_trade()` called 100+ times → buffer grows
- At backtest end: `flush()` once → single batch write

**Buffer is automatically flushed on:**
- Explicit `journal.flush()` call
- (Could add auto-flush on buffer size threshold, but not currently implemented)

---

## Database Schema

**trades table** (via DataStore):

```sql
CREATE TABLE trades (
    trade_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    strategy TEXT NOT NULL,
    direction TEXT NOT NULL,
    entry_date TEXT NOT NULL,
    entry_price REAL NOT NULL,
    shares INTEGER NOT NULL,
    exit_date TEXT NOT NULL,
    exit_price REAL NOT NULL,
    exit_reason TEXT NOT NULL,
    profit_loss REAL NOT NULL,
    profit_loss_pct REAL NOT NULL,
    r_profit REAL NOT NULL,
    holding_days INTEGER NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

---

## Related Modules

- **backtest/** — Calls `journal.record_trade()` when positions close
- **data/storage.py** — Provides SQLite persistence via `save_trades()`
- **analytics/** — Could query stored trades for historical analysis (not currently wired)
