# Analytics Module

**Purpose:** Performance reporting and chart generation from backtest results

---

## Components

**reports.py** (63 LOC) — Text-format performance reports
- Summary statistics (total trades, win rate, expectancy, profit factor)
- Equity metrics (total return, Sharpe ratio, max drawdown)
- Per-strategy breakdowns
- Formatted for CLI output

**charts.py** (400+ LOC) — Matplotlib chart generation
- Equity curve (with buy/sell markers)
- Drawdown chart (underwater equity curve)
- R-distribution histogram (profit/loss per trade in R multiples)
- Monthly returns heatmap
- Trade distribution (wins vs losses)

---

## Configuration

No external configuration — uses backtest results and matplotlib defaults.

Optional styling via matplotlib rcParams (not currently configured).

---

## Tests

See: `tests/analytics/`
- `test_reports.py` (22 tests, 100% coverage)
- `test_charts.py` (16 tests, 97% coverage)

Tests validate report formatting and chart generation (mocked rendering).

---

## Usage

### Generate Performance Report

```python
from serenity.analytics.reports import format_metrics
from serenity.backtest.engine import BacktestResult

# After running backtest
result: BacktestResult = engine.run(...)

# Print text report
report = format_metrics(result.metrics, result.trades, result.equity_curve)
print(report)
```

**Output example:**
```
════════════════════════════════════════════════════════
                BACKTEST RESULTS
════════════════════════════════════════════════════════

SUMMARY
────────────────────────────────────────────────────────
Total Trades:               47
Winning Trades:             23 (48.9%)
Losing Trades:              24 (51.1%)
Expectancy:                 0.42R
Avg Win:                    1.85R
Avg Loss:                   -0.98R
Profit Factor:              1.89

EQUITY METRICS
────────────────────────────────────────────────────────
Starting Equity:            $10,000
Final Equity:               $12,450
Total Return:               24.5%
Sharpe Ratio:               1.34
Max Drawdown:               -8.2%
Recovery Time:              42 days

PER-STRATEGY BREAKDOWN
────────────────────────────────────────────────────────
pullback:
  Trades: 28, Win Rate: 50.0%, Expectancy: 0.52R
breakout:
  Trades: 19, Win Rate: 47.4%, Expectancy: 0.28R
════════════════════════════════════════════════════════
```

### Generate Charts

```python
from serenity.analytics.charts import plot_equity_curve, plot_drawdown, plot_r_distribution
from pathlib import Path

output_dir = Path("output/charts")
output_dir.mkdir(parents=True, exist_ok=True)

# Equity curve with trade markers
plot_equity_curve(
    equity_curve=result.equity_curve,
    trades=result.trades,
    save_path=output_dir / "equity_curve.png"
)

# Drawdown chart
plot_drawdown(
    equity_curve=result.equity_curve,
    save_path=output_dir / "drawdown.png"
)

# R-distribution histogram
plot_r_distribution(
    trades=result.trades,
    save_path=output_dir / "r_distribution.png"
)
```

---

## Architecture

### Report Generation

```
BacktestResult
  ├─ metrics       → format_metrics() → Text report
  ├─ trades        ↗
  └─ equity_curve  ↗
```

Reports are pure functions — take data, return formatted strings. No side effects.

### Chart Generation

All chart functions follow the same pattern:
1. Accept data (equity_curve, trades, etc.)
2. Create matplotlib figure and axes
3. Plot data with styling
4. Optionally save to file
5. Return figure (for display or further manipulation)

**Charts are write-only** — they don't modify input data, only render it.

---

## Chart Examples

### Equity Curve
- X-axis: Date
- Y-axis: Portfolio equity ($)
- Green markers: Winning trade exits
- Red markers: Losing trade exits
- Shows capital growth over time

### Drawdown Chart
- X-axis: Date
- Y-axis: Drawdown from peak (%)
- Filled area below zero
- Shows worst losing streaks visually

### R-Distribution
- X-axis: Profit/Loss in R multiples
- Y-axis: Number of trades
- Histogram bins: -3R to +5R
- Shows trade outcome distribution (skewed right = positive expectancy)

---

## Related Modules

- **backtest/** — Provides `BacktestResult` (metrics, trades, equity curve)
- **scripts/backtest_run.py** — Calls `format_metrics()` and `plot_*()` after backtest
- **journal/** — Could generate reports from stored trades (not currently wired)
