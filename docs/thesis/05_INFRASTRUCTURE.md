# 05 -- Infrastructure Blueprint

---

## Design Principles

1. **Modular:** Each component is a self-contained module with clear inputs and outputs.
2. **Testable:** Every module can be tested in isolation with mock data.
3. **Local-first, cloud-ready:** Runs on a local machine (macOS) for development; designed for easy migration to cloud (AWS/GCP) later.
4. **Broker-agnostic:** The execution layer abstracts broker-specific APIs behind a common interface, so switching brokers does not require rewriting strategies.
5. **Reproducible:** Given the same data and parameters, the system produces identical results every time.

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Serenity Engine                      │
│                                                              │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │  DATA    │  │   STRATEGY   │  │      EXECUTION         │ │
│  │  LAYER   │──│   LAYER      │──│      LAYER             │ │
│  │          │  │              │  │                        │ │
│  │ • Ingest │  │ • Universe   │  │ • Order Management     │ │
│  │ • Store  │  │ • Signals    │  │ • Broker Adapter       │ │
│  │ • Clean  │  │ • Filters    │  │ • Paper Trading Sim    │ │
│  └──────────┘  └──────────────┘  └────────────────────────┘ │
│       │               │                    │                 │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │  RISK    │  │  BACKTEST    │  │    MONITORING          │ │
│  │  ENGINE  │  │  ENGINE      │  │    & JOURNAL           │ │
│  │          │  │              │  │                        │ │
│  │ • Sizing │  │ • Simulator  │  │ • Dashboard            │ │
│  │ • Limits │  │ • Walk-Fwd   │  │ • Trade Journal        │ │
│  │ • Kills  │  │ • Metrics    │  │ • Alerts               │ │
│  └──────────┘  └──────────────┘  └────────────────────────┘ │
│                                                              │
│  ┌──────────────────────────────────────────────────────────┐│
│  │                    DATA STORE                            ││
│  │   SQLite (local) / PostgreSQL (cloud)                    ││
│  │   • Market data  • Trades  • Metrics  • Journal          ││
│  └──────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

---

## Core Layers -- Detailed

### 1. Data Layer

**Purpose:** Ingest, clean, store, and serve market data to all other layers.

| Component | Responsibility |
|-----------|---------------|
| **Ingestion** | Fetch OHLCV data from APIs (Yahoo Finance, Alpaca, Polygon, etc.) |
| **Cleaning** | Adjust for splits, dividends; fill gaps; validate data integrity |
| **Storage** | Persist clean data in local database (SQLite) or flat files (Parquet) |
| **Serving** | Provide a unified interface for other modules to query data by symbol, date range, timeframe |

**Key requirements:**
- All data must be **adjusted** (split-adjusted, dividend-adjusted OHLCV).
- Corporate actions (splits, mergers, delistings) must be handled.
- Data quality checks: no missing bars in trading hours, no negative prices, volume sanity checks.

### 2. Universe Builder

**Purpose:** Define and maintain the set of symbols the system trades.

| Feature | Detail |
|---------|--------|
| Static universe | Manual list of symbols (e.g., S&P 500 constituents) |
| Dynamic filtering | Filter by liquidity, market cap, sector, average volume |
| Exclusion list | Symbols to never trade (penny stocks, thinly traded, etc.) |
| Refresh frequency | Weekly or on-demand |

### 3. Strategy Modules

**Purpose:** Contain the logic for signal generation per strategy.

Each strategy is an independent module that:
- Receives market data for its universe
- Computes indicators / conditions
- Emits signals: `BUY`, `SELL`, or `NO_ACTION`
- Does **not** handle sizing, risk, or execution (those are separate layers)

**Strategy interface (conceptual):**
```python
class Strategy:
    def name(self) -> str: ...
    def universe(self) -> list[str]: ...
    def compute_signals(self, data: DataFrame) -> list[Signal]: ...
    def parameters(self) -> dict: ...
```

### 4. Signal Filters

**Purpose:** Apply additional filters before a raw signal becomes an actionable trade.

Examples:
- **Regime filter:** Suppress long signals if broad market is in a downtrend.
- **Correlation filter:** Reject signals that would create excessive sector concentration.
- **Volatility filter:** Suppress entries when VIX is above a threshold.
- **Earnings filter:** Avoid entries within N days of earnings announcements.

### 5. Risk Engine

**Purpose:** Determine position size, enforce limits, trigger kill switches.

Inputs:
- Signal from strategy
- Current portfolio state (open positions, equity, drawdown)
- Risk parameters (per-trade risk %, max exposure, etc.)

Outputs:
- Approved position size (in shares or contracts)
- Or rejection (if risk limits would be breached)

See [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md) for full risk rules.

### 6. Execution Layer

**Purpose:** Translate approved trades into orders and manage order lifecycle.

| Component | Responsibility |
|-----------|---------------|
| **Order Manager** | Create, submit, track, and cancel orders |
| **Broker Adapter** | Abstract broker-specific API (IBKR, Alpaca, Schwab, etc.) |
| **Paper Trading Sim** | Simulate order fills locally for paper trading |
| **Fill Handler** | Process fills, update portfolio state, log to database |

**Broker Adapter interface (conceptual):**
```python
class BrokerAdapter:
    def submit_order(self, order: Order) -> OrderStatus: ...
    def cancel_order(self, order_id: str) -> bool: ...
    def get_positions(self) -> list[Position]: ...
    def get_account(self) -> AccountInfo: ...
```

### 7. Backtest Engine

**Purpose:** Simulate strategy performance on historical data.

| Feature | Detail |
|---------|--------|
| Event-driven simulation | Process bar-by-bar, respecting time ordering |
| Realistic fills | Model slippage (configurable: fixed or ATR-based) |
| Commission model | Per-share or per-trade commissions |
| Multi-strategy | Run multiple strategies in a single backtest |
| Walk-forward | Split data into in-sample / out-of-sample windows |
| Metrics output | Full trade log + performance metrics + equity curve |

### 8. Automated Journal

**Purpose:** Record every trade and its context automatically.

Each journal entry captures:
- Strategy name, signal type, date/time
- Entry price, stop, target
- Position size, risk amount
- Exit price, exit reason (stop hit, target hit, trailing, manual)
- R-multiple outcome
- Market context at time of trade (regime, VIX level, sector performance)

### 9. Dashboard & Analytics

**Purpose:** Visualize portfolio state, strategy performance, and risk metrics.

| View | Contents |
|------|----------|
| Portfolio overview | Total equity, drawdown, open positions |
| Strategy performance | Per-strategy equity curve, metrics, recent trades |
| Risk monitor | Current exposure, sector concentration, kill switch proximity |
| Trade journal | Searchable trade history with filtering |

**Technology:** Start simple (CLI reports + matplotlib/plotly charts). Upgrade to a web dashboard (Streamlit or Dash) when needed.

---

## Technology Stack (Recommended)

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Language | Python 3.11+ | Rich quant ecosystem, your comfort zone |
| Data storage | SQLite (local) → PostgreSQL (cloud) | Zero-config locally, scales later |
| Data format | Parquet files for bulk historical data | Fast, columnar, compact |
| Data manipulation | pandas, polars | Standard for financial data |
| Technical indicators | pandas-ta or ta-lib | Comprehensive indicator libraries |
| Backtesting | Custom engine (preferred) or vectorbt | Full control over simulation logic |
| Visualization | matplotlib, plotly | Quick charts for analysis |
| Dashboard | Streamlit (when needed) | Fast to build, Python-native |
| Scheduling | cron (local) → Airflow/Prefect (cloud) | Simple first, orchestrate later |
| Config management | YAML/TOML files | Human-readable, version-controllable |
| Testing | pytest | Standard Python testing |
| Version control | Git | Track all code and config changes |

---

## Data Store Schema (Conceptual)

```
market_data
  ├── symbol (TEXT)
  ├── date (DATE)
  ├── open, high, low, close, volume (REAL)
  └── adjusted_close (REAL)

trades
  ├── trade_id (TEXT)
  ├── strategy (TEXT)
  ├── symbol (TEXT)
  ├── direction (TEXT: LONG/SHORT)
  ├── entry_date, entry_price
  ├── exit_date, exit_price
  ├── stop_price, target_price
  ├── shares / contracts
  ├── risk_amount, r_multiple
  ├── pnl, pnl_pct
  └── exit_reason (TEXT)

strategy_metrics
  ├── strategy (TEXT)
  ├── date (DATE)
  ├── expectancy, profit_factor
  ├── win_rate, max_drawdown
  └── trade_count

portfolio_snapshots
  ├── date (DATE)
  ├── total_equity
  ├── open_positions_count
  ├── total_exposure_pct
  └── drawdown_from_peak_pct
```

---

## Project Structure (Proposed)

```
serenity/
├── config/                  # YAML/TOML configuration files
│   ├── settings.yaml        # Global settings
│   ├── strategies/          # Per-strategy config
│   └── universe/            # Universe definitions
├── src/
│   ├── data/                # Data ingestion, cleaning, storage
│   ├── universe/            # Universe builder
│   ├── strategies/          # Strategy modules
│   ├── signals/             # Signal filters
│   ├── risk/                # Risk engine, position sizing
│   ├── execution/           # Order management, broker adapters
│   ├── backtest/            # Backtesting engine
│   ├── journal/             # Automated trade journal
│   ├── dashboard/           # Analytics and visualization
│   └── utils/               # Shared utilities
├── tests/                   # Unit and integration tests
├── data/                    # Local data storage (gitignored)
├── notebooks/               # Jupyter notebooks for research
├── thesis/                  # This documentation
├── pyproject.toml           # Project config and dependencies
└── README.md
```
