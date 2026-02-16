# 06 -- Data Strategy

---

## Data Requirements

Good data is the foundation of every other component. A strategy backtested on bad data produces meaningless results. The system requires **professional-grade data** -- not necessarily expensive, but correct and complete.

### Minimum Data Standard

| Requirement | Why It Matters |
|-------------|---------------|
| **Adjusted OHLCV** | Unadjusted data creates phantom signals at split/dividend dates |
| **Corporate actions handled** | Splits, reverse splits, mergers, delistings must be reflected |
| **No survivorship bias** | Universe must include delisted stocks for accurate backtesting |
| **Realistic slippage model** | Backtests without slippage overstate performance by 15-40% |
| **Consistent timestamps** | All data aligned to market hours, no timezone mismatches |

### Data Types Needed

| Data Type | Use Case | Priority |
|-----------|----------|----------|
| Daily OHLCV (adjusted) | Core data for all strategies | **Critical** |
| Corporate actions | Data cleaning, universe management | **Critical** |
| Options chains (delayed OK) | Options strategy research, DTE/delta selection | High (Phase 2) |
| Fundamental data | Core sleeve stock selection | Medium |
| Market breadth / VIX | Regime filters | Medium |
| Earnings calendar | Earnings avoidance filter | Medium |
| Sector/industry classification | Concentration limits | Medium |

---

## Budget Tiers

The framework defines four tiers. Given the current **Lean ($0-$50/month)** budget, we start at Tier 1 and design for upgradeability.

### Tier 1: Lean ($0-$50/month) -- CURRENT

| Source | Data | Cost | Notes |
|--------|------|------|-------|
| **Yahoo Finance (yfinance)** | Daily OHLCV, adjusted | Free | Unreliable for bulk; rate limited; good enough for research |
| **Alpaca Markets API** | Daily/minute OHLCV | Free (with account) | Good quality, 5+ years history, no account minimum |
| **Alpha Vantage** | Daily OHLCV, fundamentals | Free (limited) / $50/mo | 5 calls/min on free tier |
| **FRED** | Economic indicators | Free | Useful for regime context |

**Tier 1 Strategy:** Use yfinance for quick research, Alpaca for primary data pipeline, Alpha Vantage as backup. Acceptable for backtesting and paper trading.

### Tier 2: Professional Starter ($50-$150/month)

| Source | Data | Cost |
|--------|------|------|
| **Polygon.io** | OHLCV, options, fundamentals | $29-$99/mo |
| **Tiingo** | OHLCV, news, fundamentals | $30/mo |
| **EOD Historical Data** | Global OHLCV, fundamentals | $20-$50/mo |

### Tier 3: Serious Retail ($150-$400/month)

| Source | Data | Cost |
|--------|------|------|
| **Polygon.io (enterprise)** | Full tick data, options | $199/mo |
| **Norgate Data** | Survivorship-bias-free US data | ~$200/yr |
| **IEX Cloud** | Real-time quotes, options | $100-300/mo |

### Tier 4: Options-Focused ($400+/month)

| Source | Data | Cost |
|--------|------|------|
| **ORATS** | Historical options data, analytics | $400+/mo |
| **OptionMetrics** | Academic-grade options data | Enterprise |
| **Cboe LiveVol** | Options analytics | $300+/mo |

---

## Annual Tool Cost Discipline

> Ideally < 3-5% of capital

| Capital | Max Annual Tool Spend (5%) | Monthly Budget |
|---------|---------------------------|----------------|
| $5,000 | $250 | ~$21/mo |
| $10,000 | $500 | ~$42/mo |
| $25,000 | $1,250 | ~$104/mo |
| $50,000 | $2,500 | ~$208/mo |

At Stage 1 ($5k-$15k), the lean tier is the only sensible choice. Upgrading is warranted only when the system is generating validated alpha that justifies the cost.

---

## Data Quality Checks

Every data ingestion must pass these checks before the data enters the system:

| Check | Rule |
|-------|------|
| Missing bars | No gaps during trading days (holidays excluded) |
| Negative prices | Flag and reject |
| Volume sanity | Volume must be > 0 on trading days; flag abnormally low volume |
| OHLC consistency | High >= Open, Close, Low; Low <= Open, Close, High |
| Adjustment integrity | Adjusted close should be monotonically consistent with splits |
| Staleness | Data should not be more than 1 trading day behind |

---

## Data Pipeline Design

```
[External API]
      │
      ▼
  Ingestion       Fetch raw data (daily batch or on-demand)
      │
      ▼
  Validation      Run quality checks, reject bad data
      │
      ▼
  Cleaning        Adjust for corporate actions, fill gaps
      │
      ▼
  Storage         Write to SQLite / Parquet
      │
      ▼
  Serving API     Provide clean data to strategies, backtest, dashboard
```

### Update Frequency
- **Daily:** End-of-day OHLCV update after market close (~4:30 PM ET).
- **Weekly:** Universe refresh, corporate actions check.
- **On-demand:** Full historical fetch for new symbols.

---

## Slippage Model

Backtests must model slippage realistically. The system supports configurable slippage:

| Model | Description | Suggested Default |
|-------|-------------|-------------------|
| Fixed | Fixed cents per share | $0.01-$0.03 per share |
| ATR-based | Percentage of ATR | 0.5-1% of daily ATR |
| Volume-based | Worse slippage for illiquid names | Scale with avg volume |

For Stage 1 research, use **fixed $0.02/share slippage + $0 commissions** (most brokers are commission-free now). Upgrade to ATR-based when backtests mature.
