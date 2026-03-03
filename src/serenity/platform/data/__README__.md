# Data Module

**Purpose:** Complete data pipeline — Fetch → Clean → Store → Serve historical OHLCV data

---

## Components

### Providers (Data Fetching)

**providers/base.py** (37 LOC) — Abstract `DataProvider` interface
- `fetch_daily_bars(symbol, start, end)` → DataFrame
- `fetch_multiple(symbols, start, end)` → dict[symbol, DataFrame]

**providers/yfinance_provider.py** (112 LOC) — Yahoo Finance implementation
- Rate limiting (max 2000 req/hour)
- Automatic retries with exponential backoff
- Column normalization (yfinance → standard schema)
- Adjusted price handling (splits/dividends)

### Data Quality

**cleaning.py** (145 LOC) — 6-check validation pipeline
1. **Date gaps** — Reject if >20% missing dates (stale/delisted stocks)
2. **Negatives** — Reject bars with negative OHLCV
3. **Zero volume** — Flag warning if volume = 0 (low liquidity)
4. **OHLC consistency** — Reject if high < low or close outside [low, high]
5. **Adjustment ratio** — Check for unreasonable adjusted prices
6. **Staleness** — Reject if data ends >30 days before requested end date

**Validation result:** `DataQuality(is_valid, warnings, errors)`

### Storage

**storage.py** (222 LOC) — Dual storage system
- **Parquet files:** `data/clean/daily/{SYMBOL}.parquet` — Fast bulk reads for backtesting
- **SQLite database:** `data/serenity.db` — Structured queries for metadata, trades, snapshots

**Tables:**
- `market_data_meta` — Symbol metadata (first/last date, record count, last update)
- `trades` — Closed trade records
- `positions` — Position snapshots
- `portfolio_snapshots` — Daily equity/heat/drawdown
- `strategy_metrics` — Per-strategy performance tracking
- `kill_switch_events` — Circuit breaker activation log

### Serving

**serving.py** (100 LOC) — Unified query interface
- `get_bars(symbol, start, end)` — Single symbol
- `get_multi_bars(symbols, start, end)` — Multiple symbols (parallel)
- `get_available_symbols()` — List of stored symbols
- `get_date_range(symbol)` — Data coverage for a symbol

Orchestrates: Provider → Cleaner → Store → Query

---

## Configuration

See: `config/data_providers.yaml`

```yaml
yfinance:
  enabled: true
  rate_limit_per_hour: 2000
  max_retries: 3

alpaca:
  enabled: false
  api_key_env: ALPACA_API_KEY
  api_secret_env: ALPACA_API_SECRET
```

---

## Tests

See: `tests/data/`
- `test_yfinance_provider.py` (26 tests, 100% coverage)
- `test_cleaning.py` (26 tests, 99% coverage)
- `test_storage.py` (28 tests, 100% coverage)
- `test_serving.py` (24 tests, 100% coverage)

**Total:** 104 tests, near-perfect coverage

---

## Usage

### Fetch and Store Data

```python
from serenity.data.serving import DataService
from serenity.data.providers.yfinance_provider import YFinanceProvider
from serenity.data.cleaning import DataCleaner
from serenity.data.storage import DataStore
from pathlib import Path

# Initialize pipeline
provider = YFinanceProvider()
cleaner = DataCleaner()
store = DataStore(data_dir=Path("data"))
service = DataService(provider=provider, cleaner=cleaner, store=store)

# Fetch and store
symbols = ["AAPL", "MSFT", "GOOGL"]
start = date(2020, 1, 1)
end = date(2024, 12, 31)

service.ingest_data(symbols=symbols, start=start, end=end)
```

### Query Stored Data

```python
# Get single symbol
aapl_data = service.get_bars("AAPL", start=date(2023, 1, 1), end=date(2023, 12, 31))

# Get multiple symbols (parallel)
data = service.get_multi_bars(
    symbols=["AAPL", "MSFT"],
    start=date(2023, 1, 1),
    end=date(2023, 12, 31)
)
# Returns: {"AAPL": DataFrame, "MSFT": DataFrame}

# Check available data
symbols = service.get_available_symbols()
date_range = service.get_date_range("AAPL")  # (first_date, last_date)
```

---

## Architecture

### Data Flow

```
yfinance API  →  YFinanceProvider.fetch_daily_bars()
                        ↓
              DataCleaner.validate_and_clean()     ← 6 quality checks
                        ↓
              DataStore.write_bars()                ← Parquet file per symbol
                        ↓
              DataService.get_bars(symbol, start, end)   ← Query interface
```

### Storage Layout

```
data/
├── clean/
│   └── daily/
│       ├── AAPL.parquet      # OHLCV bars (columns: date, open, high, low, close, volume, adjusted_close)
│       ├── MSFT.parquet
│       └── ...
└── serenity.db               # SQLite (metadata + trades + snapshots)
```

### Why Dual Storage?

- **Parquet:** Fast columnar reads for backtesting (load 5 years × 500 symbols in seconds)
- **SQLite:** Structured queries for trades, snapshots, metadata (relational data)

Each optimized for its use case.

---

## Related Modules

- **universe/** — Uses DataService to validate symbol availability
- **backtest/** — Loads data via `get_multi_bars()` for backtest runs
- **strategies/** — Receive OHLCV DataFrames from backtest engine
- **journal/** — Writes trades to SQLite via DataStore
