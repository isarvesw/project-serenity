Serenity System Architecture Plan                      

Context

Serenity is a systematic trading system for US Equities + Options at Stage 1 (Research & Learning, $5k-$15k). The thesis is complete; this plan defines the system architecture before we start coding. Decisions: Python 3.11+, uv, yfinance (first data adapter), Alpaca (first broker), YAML config, SQLite + Parquet, custom event-driven backtest engine.

---
1. Project Structure
serenity/
├── pyproject.toml                  # uv project config
├── CLAUDE.md
├── thesis/                         # Thesis docs (exists)
├── .worklogs/                      # Worklogs
│
├── config/                         # All YAML configuration
│   ├── settings.yaml               # Global: equity, paths, logging
│   ├── risk.yaml                   # Risk ladder: heat, throttle, kills
│   ├── strategies/                 # One YAML per strategy
│   │   ├── swing_trend.yaml
│   │   ├── positional_trend.yaml
│   │   └── breakout.yaml
│   ├── universes/                  # Universe filter definitions
│   │   ├── swing_universe.yaml
│   │   └── positional_universe.yaml
│   ├── backtest.yaml               # Slippage, commissions, date ranges
│   └── data_providers.yaml         # Provider configs
│
├── src/serenity/                   # Main package (src layout)
│   ├── __init__.py
│   ├── config/                     # Config loading & validation
│   │   ├── loader.py               # YAML loading, merging
│   │   └── models.py               # Dataclass/Pydantic config models
│   ├── core/                       # Shared domain types
│   │   ├── models.py               # Bar, Signal, Trade, Position, Order
│   │   ├── enums.py                # Direction, ExitReason, OrderType
│   │   ├── events.py               # Event types for backtest engine
│   │   └── time_utils.py           # Trading calendar, timezone helpers
│   ├── data/                       # Data layer
│   │   ├── providers/
│   │   │   ├── base.py             # Abstract DataProvider
│   │   │   ├── yfinance_provider.py
│   │   │   └── alpaca_provider.py  # (later)
│   │   ├── cleaning.py             # Validation & cleaning (6 quality checks)
│   │   ├── storage.py              # SQLite + Parquet read/write
│   │   └── serving.py              # Unified data query API
│   ├── universe/
│   │   └── builder.py              # Config-driven universe filtering
│   ├── strategy/
│   │   ├── base.py                 # Abstract Strategy class
│   │   ├── registry.py             # Strategy discovery & registration
│   │   ├── swing_trend.py
│   │   ├── positional_trend.py     # (Q2)
│   │   └── breakout.py             # (Q2)
│   ├── signals/
│   │   ├── models.py               # MarketContext
│   │   └── filters.py              # Regime, volatility filters
│   ├── risk/
│   │   ├── engine.py               # Core risk engine
│   │   ├── position_sizer.py       # R-based sizing
│   │   ├── exposure.py             # Heat, cluster tracking
│   │   └── kill_switch.py          # Kill switch monitor
│   ├── backtest/
│   │   ├── engine.py               # Event-driven backtest loop
│   │   ├── simulator.py            # Fill simulation (slippage)
│   │   ├── walk_forward.py         # Walk-forward testing
│   │   └── metrics.py              # Performance metrics calculator
│   ├── journal/
│   │   └── journal.py              # Automated trade logging
│   ├── execution/                  # (Q3+)
│   │   ├── order.py                # Order model & manager
│   │   └── brokers/
│   │       ├── base.py             # Abstract BrokerAdapter
│   │       ├── paper.py            # Paper trading simulator
│   │       └── alpaca_broker.py    # (Q4)
│   └── analytics/
│       ├── reports.py              # Text/CLI reports
│       └── charts.py               # matplotlib/plotly charts
│
├── tests/                          # Mirrors src/serenity structure
│   ├── conftest.py
│   ├── config/
│   ├── data/
│   ├── strategy/
│   ├── risk/
│   ├── backtest/
│   └── ...
│
├── data/                           # Local data storage (GITIGNORED)
│   ├── raw/
│   ├── clean/daily/                # symbol.parquet per ticker
│   ├── universe/
│   └── serenity.db                 # SQLite database
│
├── notebooks/                      # Jupyter for research
└── scripts/                        # CLI entry points
    ├── ingest.py                   # Daily data ingestion
    ├── backtest_run.py             # Run a backtest
    └── report.py                   # Generate reports
---
2. Module Architecture

2.1 Core Module (core/)

Pure data types shared across all modules. No behavior, no dependencies.
# models.py
@dataclass(frozen=True)
class Bar:
    symbol: str; date: date; open: float; high: float; low: float
    close: float; volume: int; adjusted_close: float

@dataclass
class Signal:
    strategy: str; symbol: str; direction: Direction
    entry_price: float; stop_price: float; target_price: float | None
    timestamp: datetime; strength: float; metadata: dict

@dataclass
class Position:
    position_id: str; strategy: str; symbol: str; direction: Direction
    entry_date: date; entry_price: float; shares: int
    stop_price: float; target_price: float | None; risk_amount: float
    status: PositionStatus

@dataclass
class Trade:
    trade_id: str; position: Position; exit_date: date; exit_price: float
    exit_reason: ExitReason; pnl: float; r_multiple: float; holding_days: int

# enums.py
class Direction(Enum): LONG = "LONG"; SHORT = "SHORT"

class ExitReason(Enum): STOP_HIT, TARGET_HIT, TRAILING_STOP, TIME_EXIT, KILL_SWITCH, MANUAL

2.2 Config Module (config/)
Loads all YAML files into typed Python objects. Validates at load time. Every module receives config via constructor injection.

2.3 Data Module (data/)
- DataProvider (abstract) → YFinanceProvider (first impl), AlpacaProvider (later)
- DataCleaner → Runs 6 quality checks: no gaps, no negative prices, volume > 0, OHLC consistency, adjustment integrity, staleness ≤ 1 day
- DataStore → Parquet for OHLCV, SQLite for metadata
- DataService → Unified query API (only thing other modules import)

2.4 Strategy Module (strategy/)
Strategies are pure signal generators. They receive data, return signals. No side effects, no knowledge of risk or execution.

class Strategy(ABC):
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def compute_signals(self, data: dict[str, pd.DataFrame], as_of_date: date) -> list[Signal]: ...

    @property
    @abstractmethod
    def required_lookback_days(self) -> int: ...

New strategy = one Python file + one YAML config. No changes to backtest/risk/data.

2.5 Risk Module (risk/)

The gatekeeper. RiskEngine.evaluate(signal) checks in order:
1. Kill switch status → halt if triggered
2. Drawdown level → apply throttle to R
3. Volatility adjustment → reduce heat cap if VIX/ATR > 80th percentile
4. Cluster limits (per-strategy, per-sector, per-direction)
5. Portfolio heat cap
6. Position sizing (shares = equity × r_percent / risk_per_share)

Returns RiskDecision(approved, shares, risk_amount, rejection_reason).

2.6 Backtest Module (backtest/)

Event-driven loop — one date at a time:

for each date:
  1. Check exits (stops, targets, trailing) for open positions
  2. Run each strategy's compute_signals()
  3. Filter signals through SignalPipeline
  4. Evaluate signals through RiskEngine
  5. Simulate fills for approved orders (next bar open + slippage)
  6. Update portfolio state
  7. Record daily snapshot

Same logical flow for live trading — only the fill mechanism changes.

---

3. Config Architecture (YAML)

config/settings.yaml

account:
  initial_equity: 10000.0
  currency: USD

paths:
  data_dir: data/
  clean_dir: data/clean/daily/
  db_path: data/serenity.db

logging:
  level: INFO

config/risk.yaml

r_percent: 0.01                     # 1% per trade

max_heat_r: 5.0                     # Max total open R

cluster_limits:
  max_per_strategy: 3
  max_per_sector: 3
  max_same_direction: 4

drawdown_throttle:
  - level: normal
    dd_range: [0.0, 0.10]
    r_percent: 0.01
    max_heat_r: 5.0
  - level: moderate
    dd_range: [0.10, 0.15]
    r_percent: 0.0075
    max_heat_r: 4.0
  - level: severe
    dd_range: [0.15, 0.20]
    r_percent: 0.005
    max_heat_r: 3.0
  - level: halt
    dd_range: [0.25, 1.0]
    r_percent: 0.0
    max_heat_r: 0.0

volatility_adjustment:
  enabled: true
  vix_percentile_threshold: 80
  heat_reduction_r: 1.0

kill_switches:
  negative_expectancy: { rolling_trades: 30, threshold_r: 0.0 }
  max_drawdown: { multiplier: 1.5 }
  low_profit_factor: { rolling_trades: 20, threshold: 1.1 }

config/strategies/swing_trend.yaml

name: swing_trend
enabled: true
universe: swing_universe
instrument_mode: stocks_only

parameters:
  trend_ma_period: 50
  entry_ma_period: 20
  rsi_period: 14
  rsi_range: [40, 50]
  atr_period: 14

entry_rules:
  price_above_ma: 50
  pullback_to_ma: 20
  confirmation: bullish_reversal

stop_rules:
  method: atr_multiple
  atr_multiple: 1.2

exit_rules:
  primary_target_r: 2.5
  trailing: { method: atr, atr_multiple: 1.0, activate_after_r: 2.5 }

config/universes/swing_universe.yaml

name: swing_universe
refresh_frequency: monthly

filters:
  market_cap_min: 2_000_000_000
  avg_daily_volume_min: 1_000_000
  price_min: 10.0

source:
  base_list: sp500

config/backtest.yaml

slippage: { model: fixed, fixed_per_share: 0.02 }
commissions: { model: zero }
defaults: { start_date: "2019-01-01", end_date: "2024-12-31" }

walk_forward:
  is_window_days: 756       # ~3 years
  oos_window_days: 252      # ~1 year
  step_days: 126             # ~6 months

---

4. Database Schema (SQLite)

-- Parquet handles OHLCV data; SQLite handles metadata + trades + state

CREATE TABLE market_data_meta (
    symbol TEXT PRIMARY KEY,
    first_date DATE, last_date DATE, bar_count INTEGER, last_updated TIMESTAMP
);

CREATE TABLE trades (
    trade_id TEXT PRIMARY KEY,
    strategy TEXT NOT NULL, symbol TEXT NOT NULL,
    direction TEXT NOT NULL, -- LONG/SHORT
    entry_date DATE, entry_price REAL,
    exit_date DATE, exit_price REAL,
    stop_price REAL, target_price REAL,
    shares INTEGER, risk_amount REAL,
    r_multiple REAL, pnl REAL, pnl_pct REAL,
    exit_reason TEXT, holding_days INTEGER,
    source TEXT NOT NULL, -- backtest/paper/live
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_trades_strategy ON trades(strategy);
CREATE INDEX idx_trades_entry_date ON trades(entry_date);
CREATE TABLE positions (
    position_id TEXT PRIMARY KEY,
    strategy TEXT, symbol TEXT, direction TEXT,
    entry_date DATE, entry_price REAL, shares INTEGER,
    stop_price REAL, target_price REAL, risk_amount REAL,
    current_stop REAL, status TEXT, source TEXT,
    created_at TIMESTAMP, updated_at TIMESTAMP
);

CREATE TABLE portfolio_snapshots (
    snapshot_date DATE, source TEXT,
    total_equity REAL, open_positions_count INTEGER,
    total_heat_r REAL, drawdown_from_peak_pct REAL, peak_equity REAL,
    PRIMARY KEY (snapshot_date, source)
);

CREATE TABLE strategy_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy TEXT, computed_date DATE, source TEXT,
    trade_count INTEGER, expectancy_r REAL, profit_factor REAL,
    win_rate REAL, max_drawdown_pct REAL, sharpe_ratio REAL,
    UNIQUE(strategy, computed_date, source)
);

CREATE TABLE kill_switch_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy TEXT, triggered_date DATE, reason TEXT,
    metrics_json TEXT, resolved_date DATE
);
---

5. Data Flow
[yfinance API] → DataProvider.fetch() → DataCleaner.validate() → DataStore.write() → Parquet files
                                                                                        ↓
DataService.get_bars() ← ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─┘
        ↓
Strategy.compute_signals() → list[Signal]
        ↓
SignalPipeline.process() → filtered signals
        ↓
RiskEngine.evaluate() → RiskDecision (approved/rejected + sizing)
        ↓
FillSimulator (backtest) OR BrokerAdapter (live) → Fill
        ↓
Portfolio state updated → TradeJournal logs → PerformanceMetrics calculated
Key: strategies, risk, signals, and journal are identical in backtest and live. Only the fill mechanism changes.
---

6. Implementation Order (Phase 1 / Q1)
┌──────┬─────────────────────────────────┬───────┬───────────────────────────────────────────────────────┐
│ Step │             Module              │ Weeks │                       Done When                       │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 1    │ Project skeleton + config       │ 1     │ uv run pytest passes, config loads                    │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 2    │ Data pipeline                   │ 2-4   │ Can fetch, clean, store, query 5yr S&P 500 data       │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 3    │ Universe builder                │ 4-5   │ Produces filtered symbol lists from config            │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 4    │ Strategy framework + SwingTrend │ 5-7   │ Generates correct signals from known input data       │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 5    │ Risk engine                     │ 6-8   │ Sizes positions, applies throttle, rejects violations │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 6    │ Backtest engine                 │ 7-10  │ Full end-to-end backtest with performance report      │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 7    │ Walk-forward framework          │ 10-12 │ IS/OOS testing with degradation ratio                 │
├──────┼─────────────────────────────────┼───────┼───────────────────────────────────────────────────────┤
│ 8    │ Basic reporting (charts + text) │ 12    │ Equity curve, drawdown, R-distribution visuals        │
└──────┴─────────────────────────────────┴───────┴───────────────────────────────────────────────────────┘

Phase 1 exit criteria: Can run a complete backtest of SwingTrend on 5 years of data, walk-forward test it, and generate a full performance report for Lab Validation (Backtest phase).
Future Phases (design interfaces now, build later)
- Q2: Positional + Breakout strategies, signal filters, multi-strategy backtesting, trade journal
- Q3: Paper trading (PaperBroker), daily automation (cron), Streamlit dashboard
- Q4: Alpaca live broker, small capital deployment, monitoring

---

7. Design Principles
1. Simple: No message queues, no async, no microservices. For-loops and function calls.
2. Config-driven: Every thesis parameter in YAML. Code reads config, never hardcodes thresholds.
3. Testable: Constructor injection, no global state, mock-friendly interfaces.
4. Minimal coupling: Strategies don't know about risk. Risk doesn't know about strategies. Backtest orchestrates.
5. Stock-only Stage 1: Options fields exist in models for forward-compat, but instrument_mode: stocks_only in all Phase 1 configs.

---

Verification

After Phase 1 implementation:
1. uv run pytest — all tests pass
2. uv run python scripts/ingest.py — fetches and stores clean market data
3. uv run python scripts/backtest_run.py --strategy swing_trend — runs full backtest
4. Output: equity curve chart, drawdown chart, performance metrics for Lab Validation
5. Walk-forward results show OOS degradation ratio