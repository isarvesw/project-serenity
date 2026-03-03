# Backtest Module

**Purpose:** Event-driven backtest engine, performance metrics calculation, and walk-forward testing framework

---

## Components

**engine.py** (400+ LOC) — Event-driven backtest loop
- Daily loop: check exits → fill orders → generate signals → evaluate risk → update state
- Portfolio state management (equity, cash, positions, equity curve)
- Next-bar execution model (signal on day N → fill at day N+1 open)
- Exit management (stops, targets, trailing stops)

**simulator.py** (106 LOC) — Order fill simulation
- Fills at next bar's open price ± slippage
- Validates fills are within bar's high/low range
- Commission model (zero for Phase 1)
- Reject fills if price outside realistic range

**metrics.py** (179 LOC) — Performance metrics calculation
- Trade-based: Win rate, expectancy R, avg win/loss, profit factor
- Equity-based: Total return, Sharpe ratio, max drawdown, recovery time
- Per-strategy breakdowns
- Calculated from closed trades + equity curve

**walk_forward.py** (208 LOC) — Rolling IS/OOS window testing
- Splits data into in-sample (training) / out-of-sample (validation) windows
- Typical config: 2yr IS, 1yr OOS, 6mo step (rolling forward)
- Computes degradation ratio: OOS expectancy / IS expectancy
- Validates strategy robustness (good if OOS ≥ 65% of IS performance)

---

## Configuration

See: `config/backtest.yaml`

```yaml
backtest:
  slippage:
    stocks:
      fixed_per_share: 0.02      # $0.02/share slippage
      percentage: 0.0            # No percentage-based slippage
    options:
      fixed_per_contract: 0.05
      percentage: 0.01

  commissions:
    stocks:
      per_share: 0.0             # Zero commissions (Phase 1)
      minimum: 0.0
    options:
      per_contract: 0.65

  defaults:
    start_date: "2020-01-01"     # Default backtest start
    end_date: null               # null = today

  walk_forward:
    is_period_days: 504          # 2 years in-sample (~252 trading days/yr)
    oos_period_days: 252         # 1 year out-of-sample
    step_days: 126               # 6 months step forward
```

---

## Tests

See: `tests/backtest/`
- `test_engine.py` (12 tests, 86% coverage)
- `test_simulator.py`
- `test_metrics.py`
- `test_walk_forward.py` (30 tests, 100% coverage)

**Coverage:** Core engine heavily tested, edge cases for exits/fills/position mgmt.

---

## Usage

### Run a Simple Backtest

```python
from serenity.backtest.engine import BacktestEngine
from serenity.risk.engine import RiskEngine
from serenity.backtest.simulator import FillSimulator
from serenity.data.serving import DataService
from serenity.strategies.pullback import Pullback

# Initialize components
risk_engine = RiskEngine(risk_config)
fill_sim = FillSimulator(slippage_config, commissions_config)
strategies = [Pullback(strategy_config)]

engine = BacktestEngine(
    strategies=strategies,
    risk_engine=risk_engine,
    fill_simulator=fill_sim,
    initial_equity=10000.0
)

# Load data
data_service = DataService(...)
symbols = ["AAPL", "MSFT", "GOOGL"]
data = data_service.get_multi_bars(
    symbols=symbols,
    start=date(2020, 1, 1),
    end=date(2023, 12, 31)
)

# Run backtest
result = engine.run(
    data=data,
    start_date=date(2020, 1, 1),
    end_date=date(2023, 12, 31)
)

# Inspect results
print(f"Total trades: {len(result.trades)}")
print(f"Final equity: ${result.final_equity:,.2f}")
print(f"Win rate: {result.metrics.win_rate:.1%}")
print(f"Expectancy: {result.metrics.expectancy_r:.2f}R")
print(f"Max drawdown: {result.metrics.max_drawdown_pct:.1%}")
```

### Run Walk-Forward Test

```python
from serenity.backtest.walk_forward import WalkForwardAnalyzer

analyzer = WalkForwardAnalyzer(
    engine=engine,
    is_period_days=504,    # 2 years
    oos_period_days=252,   # 1 year
    step_days=126          # 6 months
)

wf_result = analyzer.run(
    data=data,
    start_date=date(2015, 1, 1),
    end_date=date(2023, 12, 31)
)

# Analyze IS vs OOS performance
for window in wf_result.windows:
    print(f"Window {window.window_id}:")
    print(f"  IS:  {window.is_result.metrics.expectancy_r:.2f}R")
    print(f"  OOS: {window.oos_result.metrics.expectancy_r:.2f}R")
    print(f"  Degradation: {window.degradation_ratio:.1%}")

# Overall degradation
print(f"\nAvg OOS performance: {wf_result.avg_oos_expectancy:.2f}R")
print(f"Avg degradation: {wf_result.avg_degradation_ratio:.1%}")
```

---

## Architecture

### The Daily Backtest Loop

For each trading day in the backtest period:

```
1. Check Exits
   │ → Scan all open positions
   │ → For each position:
   │     - Stop hit? (low ≤ stop_price)
   │     - Target hit? (high ≥ target_price)
   │     - Trailing stop hit? (calculate new trailing level)
   │ → Close positions that hit exits
   │ → Record closed positions as Trade objects
   ↓
2. Fill Pending Orders
   │ → For each order created yesterday:
   │     - Fill at today's open ± slippage
   │     - Validate fill within today's [low, high] range
   │     - If valid: create Position, deduct cash
   │     - If invalid: cancel order, log rejection
   ↓
3. Generate Signals
   │ → For each enabled strategy:
   │     - strategy.compute_signals(data, as_of_date)
   │     - Strategies receive full OHLCV history up to today
   │     - Return list of Signal objects
   ↓
4. Evaluate Risk
   │ → For each signal:
   │     - risk_engine.evaluate(signal, portfolio_state)
   │     - If approved: create Order with calculated shares
   │     - If rejected: discard signal, log reason
   ↓
5. Update Portfolio State
   │ → Recalculate:
   │     - Current position values (shares × current_price)
   │     - Equity = cash + sum(position values)
   │     - Heat = sum(R at risk in open positions)
   │     - Drawdown = (peak_equity - current_equity) / peak_equity
   ↓
6. Record Daily Snapshot
   │ → Append to equity_curve:
   │     {date, equity, cash, num_positions, heat_r, drawdown_pct}
   ↓
Next day
```

### Next-Bar Execution Model

**Key principle:** No look-ahead bias.

```
Day N (4:00 PM close):
  - Strategy sees OHLC data through Day N close
  - Generates signal with entry = Day N+1 expected open
  - Risk engine approves → creates Order

Day N+1 (9:30 AM open):
  - Order filled at actual open price ± slippage
  - Position opened
```

**Example:**
- Day 1 (Mon): AAPL closes at $150. Strategy signals entry at $150.50 (expected open)
- Day 2 (Tue): AAPL opens at $151. Fill at $151.02 (open + $0.02 slippage)

This simulates realistic execution delays.

### Walk-Forward Windows

```
Data: 2015 ────────────────────────────────────────────── 2023

Window 1:
  IS:  [2015-01 ═══════ 2017-01]
  OOS:           [2017-01 ─── 2018-01]

Window 2:  (step forward 6mo)
  IS:        [2015-07 ═══════ 2017-07]
  OOS:                 [2017-07 ─── 2018-07]

Window 3:
  IS:              [2016-01 ═══════ 2018-01]
  OOS:                       [2018-01 ─── 2019-01]

... (continue rolling forward)
```

**Analysis:**
- If OOS consistently ≥ 65% of IS: Strategy is robust (not overfit)
- If OOS < 50% of IS: Strategy may be curve-fit to IS data (red flag)

---

## Related Modules

- **strategies/** — Generate signals fed into backtest loop
- **risk/** — Evaluates every signal before creating orders
- **data/** — Provides OHLCV history for backtest
- **analytics/** — Consumes BacktestResult to generate reports/charts
- **journal/** — Stores closed trades from backtest to SQLite
