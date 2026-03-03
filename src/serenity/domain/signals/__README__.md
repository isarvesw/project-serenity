# Signals Module

**Purpose:** Post-strategy signal filtering — suppress signals based on market regime, volatility, or other global conditions

---

## Components

**models.py** (31 LOC) — MarketContext dataclass
- `vix_level` — Current VIX (volatility index)
- `market_trend` — Bull/bear/neutral classification
- `spy_position` — SPY price relative to moving averages

**filters.py** (100 LOC) — SignalPipeline
- `RegimeFilter` — Suppress long signals in bear markets
- `VolatilityFilter` — Suppress all signals when VIX > threshold
- Composable pipeline (add filters as needed)

---

## Configuration

No external configuration yet — filters are hardcoded or passed at initialization.

Future: Move thresholds (VIX limit, trend MA periods) to `config/signals.yaml`.

---

## Tests

See: `tests/signals/`
- Tests for individual filters (regime, volatility)
- Pipeline composition tests

---

## Usage (Future)

**Note:** This module is built but **not yet wired into the backtest engine**. Current backtest flow:

```
Strategy.compute_signals() → RiskEngine.evaluate()
```

**Planned future flow:**

```
Strategy.compute_signals() → SignalPipeline.filter() → RiskEngine.evaluate()
```

### Example (when wired):

```python
from serenity.signals.filters import SignalPipeline, RegimeFilter, VolatilityFilter
from serenity.signals.models import MarketContext

# Build pipeline
pipeline = SignalPipeline(
    filters=[
        RegimeFilter(min_trend_score=0.5),   # Only trade in bull/neutral
        VolatilityFilter(max_vix=30)         # Don't trade when VIX > 30
    ]
)

# Get market context (from SPY/VIX data)
context = MarketContext(
    vix_level=25.0,
    market_trend="bull",
    spy_position=1.05  # 5% above 200 MA
)

# Filter signals
raw_signals = [signal1, signal2, signal3]
filtered = pipeline.filter(raw_signals, context)

# Some signals may be suppressed
print(f"{len(raw_signals)} raw → {len(filtered)} after filtering")
```

---

## Architecture

### Signal Filtering Pipeline

```
Strategy 1  ─┐
Strategy 2  ─┼─→ [Raw Signals]
Strategy 3  ─┘        │
                      ↓
           SignalPipeline.filter(signals, market_context)
                      │
       ┌──────────────┼──────────────┐
       │              │              │
  RegimeFilter   VolatilityFilter  (others)
       │              │              │
       └──────────────┼──────────────┘
                      ↓
              [Filtered Signals]
                      │
                      ↓
           RiskEngine.evaluate()
```

### Filter Interface

Each filter implements:

```python
class SignalFilter(ABC):
    @abstractmethod
    def apply(self, signals: list[Signal], context: MarketContext) -> list[Signal]:
        """Return signals that pass this filter."""
        pass
```

Filters are composable — pipeline applies them in sequence.

---

## Filter Examples

### RegimeFilter

**Logic:** Suppress long signals in bear markets, suppress short signals in bull markets.

```python
if context.market_trend == "bear" and signal.direction == Direction.LONG:
    suppress(signal)  # Don't go long in bear markets
```

**Use case:** Avoid fighting the overall market trend.

### VolatilityFilter

**Logic:** Suppress all signals when VIX exceeds threshold.

```python
if context.vix_level > self.max_vix:
    suppress_all(signals)  # Don't trade in extreme volatility
```

**Use case:** Avoid whipsaws during market panic (VIX > 30 = high vol).

---

## Current Status

**Built but not integrated.**

**To integrate:**
1. Wire `SignalPipeline` into `BacktestEngine.run()` loop
2. Fetch market context (VIX, SPY) from data service
3. Call `pipeline.filter(signals, context)` before passing to risk engine
4. Add configuration section `config/signals.yaml`

**Decision deferred to Phase 2** — Stage 1 focuses on strategy validation without market filters. Filters will be added when trading multiple uncorrelated strategies that need global risk controls.

---

## Related Modules

- **strategies/** — Generate raw signals
- **risk/** — Evaluates filtered signals (will receive post-filter signals)
- **backtest/** — Will call SignalPipeline during daily loop
- **data/** — Will provide VIX/SPY data for MarketContext
