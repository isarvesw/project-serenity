# Universe Module

**Purpose:** Config-driven stock universe filtering — select tradeable symbols from a base list

---

## Components

**builder.py** (131 LOC) — UniverseBuilder
- Applies filters (market cap, volume, price, data availability)
- Starts from hardcoded S&P 500 sample list
- Uses DataService to validate actual data exists
- Returns list of symbols that pass all filters

---

## Configuration

See: `config/universes/swing_universe.yaml`

```yaml
name: swing_universe
description: "Medium-liquidity S&P 500 stocks for swing trading"

base_list: sp500       # Hardcoded S&P 500 sample in builder.py

filters:
  min_market_cap_millions: 2000    # $2B+ market cap
  min_avg_volume: 1000000          # 1M+ daily volume
  min_price: 10.0                  # $10+ per share
  max_price: null                  # No upper limit

data_requirements:
  min_history_days: 252            # Need at least 1 year of data
  data_quality_threshold: 0.95     # 95%+ data completeness
```

---

## Tests

See: `tests/universe/test_builder.py` (15 tests, 98% coverage)

2 tests skipped (bug in actual vs expected data availability check).

---

## Usage

```python
from serenity.universe.builder import UniverseBuilder
from serenity.data.serving import DataService
from serenity.config.models import UniverseConfig

# Initialize
data_service = DataService(...)
config = UniverseConfig(
    name="swing_universe",
    base_list="sp500",
    filters={
        "min_market_cap_millions": 2000,
        "min_avg_volume": 1000000,
        "min_price": 10.0
    },
    data_requirements={
        "min_history_days": 252,
        "data_quality_threshold": 0.95
    }
)

builder = UniverseBuilder(data_service)

# Build universe
symbols = builder.build_universe(
    config=config,
    as_of_date=date(2024, 1, 1)
)

print(f"Universe contains {len(symbols)} symbols: {symbols}")
# Example: ["AAPL", "MSFT", "GOOGL", "AMZN", "META", ...]
```

---

## Architecture

### Filtering Pipeline

```
Hardcoded S&P 500 list (100 symbols)
  ↓
Filter 1: Market cap ≥ $2B
  ↓ (80 symbols pass)
Filter 2: Avg volume ≥ 1M shares/day
  ↓ (65 symbols pass)
Filter 3: Price ≥ $10
  ↓ (60 symbols pass)
Filter 4: Data availability (1yr+ history, 95%+ complete)
  ↓ (55 symbols pass)
Final universe: 55 symbols
```

### Data Availability Check

Uses `DataService.get_date_range(symbol)` to verify:
1. Symbol has data stored locally
2. Data covers at least `min_history_days` before `as_of_date`
3. Data completeness ≥ threshold (few gaps)

**Rationale:** Avoid including symbols with missing data that would cause strategy errors or misleading backtest results.

---

## Current Limitations

**Hardcoded base list:** The S&P 500 sample is hardcoded in `builder.py` (~50 LOC of symbol lists). Future improvement: load from external file or API.

**Static filters:** Market cap and volume thresholds are point-in-time checks. True market cap filtering would require historical fundamental data (not currently available).

**Universe composition changes not tracked:** If a symbol drops below thresholds mid-backtest, it's not removed. Universe is static for the backtest period.

---

## Related Modules

- **data/** — Uses `DataService` to validate symbol availability
- **strategies/** — Strategies receive universe symbols to scan for signals
- **config/** — Loads `UniverseConfig` from YAML files
