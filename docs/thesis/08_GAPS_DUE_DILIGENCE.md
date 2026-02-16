# 08 -- Gaps & Due Diligence

### Open items to be researched, defined, and incorporated before live deployment.

---

## Status Key

- [ ] **Open** -- Not yet addressed
- [x] **Resolved** -- Researched and incorporated into the relevant thesis document

---

## GAP-01: Gap Risk & Stop Loss Reality

**Severity:** High
**Affects:** [03_STRATEGY_FRAMEWORK.md](03_STRATEGY_FRAMEWORK.md), [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md)

Stops are not guarantees. Stocks gap overnight on earnings, news, macro events. A 1.0 ATR stop can easily become a 3R loss if the stock gaps through it. Options gap even harder due to delta + IV shifts.

**To resolve:**
- Define maximum overnight exposure rules
- Build a catalyst calendar filter (earnings, FDA, legal, macro events)
- Acknowledge in risk math that actual losses will exceed stop distance -- budget for 1.2-1.5x intended R on average
- Consider whether certain positions should be closed before known catalysts
- Define rules for handling gap-through-stop scenarios (exit at open vs. hold and reassess)

---

## GAP-02: Options Theta Drag & Liquidity

**Severity:** High
**Affects:** [03_STRATEGY_FRAMEWORK.md](03_STRATEGY_FRAMEWORK.md) (Options Playbook)

The options playbook underestimates the real-world cost of long options:
- Bid-ask spreads: 2-5% of premium per side (4-10% round trip)
- Theta decay: 15-25% premium loss over 10 days on a 30-60 DTE option, even if the stock is flat
- The -35% premium stop can be triggered by time decay alone, not directional wrongness
- Small account sizing (doc 04 example) often results in zero-contract positions

**To resolve:**
- Add minimum liquidity filters: open interest > X, bid-ask spread < Y% of premium
- Model theta drag explicitly in backtest expectancy calculations
- Defer options trading to Stage 2 minimum -- stock-only at Stage 1
- Define which universe of stocks has sufficient options liquidity for the system
- Add option assignment risk rules (especially ITM calls near ex-dividend)

---

## GAP-03: Tax Impact & Wash Sale Rules

**Severity:** Medium
**Affects:** [02_PORTFOLIO_ARCHITECTURE.md](02_PORTFOLIO_ARCHITECTURE.md), [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md)

Swing trading generates short-term capital gains taxed at ordinary income rates. This materially affects net returns and the real comparison between core (long-term gains) and satellite (short-term gains) sleeves.

**To resolve:**
- Add a tax awareness section to the thesis
- Track cost basis from day 1 in the trade journal schema
- Understand wash sale rules: selling at a loss and re-entering the same symbol within 30 days disallows the loss deduction -- this *will* happen in systematic swing trading
- Consider whether trade frequency targets should factor in after-tax returns
- Evaluate whether a tax-advantaged account (IRA) should be used for the satellite sleeve

---

## GAP-04: Regime Filter Definition -- PARTIALLY RESOLVED

**Severity:** High
**Affects:** [03_STRATEGY_FRAMEWORK.md](03_STRATEGY_FRAMEWORK.md) (Defensive / Regime Awareness bucket)

### What's been decided (see [chats/regime_discussion.md](chats/regime_discussion.md)):
- **Architecture:** Regime-agnostic core strategies with a risk-adaptive overlay. The system does NOT switch between different strategy engines based on regime. Instead, it adjusts risk exposure (position size, stop width, entry rate) while keeping strategy logic unchanged.
- **Philosophy:** Adapt risk, not logic. This aligns with Serenity's principles of simplicity, operational calm, and low overfitting risk.
- **Response actions:** When the overlay triggers -- reduce position size, widen stops, reduce new entries.
- **Scope:** The overlay is a global portfolio-level filter, not per-strategy.

### What still needs to be defined:
- [ ] **Concrete trigger signal(s).** What specific indicator(s) activate the risk overlay? Candidate approaches:
  - **200-day SMA filter:** S&P 500 above 200 SMA = risk-on, below = risk-off
  - **Market breadth:** % of stocks above their 50 DMA (e.g., >60% = healthy, <40% = caution, <25% = defensive)
  - **VIX regime:** VIX < 20 = normal, 20-30 = elevated, >30 = crisis
  - **Composite:** Combine 2-3 of the above into a simple scoring model
- [ ] **Response tiers with specific numbers.** How much does sizing reduce at each level? (e.g., caution = -25%, defensive = -50%, crisis = halt new entries)
- [ ] **Backtest the overlay's impact** on overall portfolio performance -- does it improve risk-adjusted returns or just reduce total returns?
- [ ] **Transition rules.** How quickly does the overlay activate and deactivate? Immediate on signal, or phased over N days?

---

## GAP-05: Core Sleeve Selection & Management

**Severity:** Medium
**Affects:** [02_PORTFOLIO_ARCHITECTURE.md](02_PORTFOLIO_ARCHITECTURE.md)

The core sleeve says "blue-chip, quality growth, 1-3 year hold" but has no defined selection criteria, entry rules, rebalancing process, or exit triggers. The satellite sleeve has pages of rules; the core sleeve has a paragraph.

**To resolve:**
- Define "quality" with measurable criteria (e.g., ROE > X%, debt/equity < Y, revenue growth > Z%)
- Define the selection universe (S&P 500? Top 100 by market cap? Sector-balanced?)
- Define portfolio construction (equal weight? market-cap weight? factor-based?)
- Define rebalancing frequency and trigger (quarterly calendar? drift-based?)
- Define exit/sell triggers (fundamental deterioration, price below X moving average, position hits loss threshold)
- Decide whether the core sleeve is actively managed or passively indexed (e.g., just buy SPY/VOO)

---

## GAP-06: Career/Income Correlation Risk

**Severity:** Low-Medium
**Affects:** [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md)

The thesis discusses sector concentration within the portfolio but not correlation with the operator's external financial situation. If you work in tech and trade tech stocks, a sector crash creates simultaneous portfolio losses and career risk.

**To resolve:**
- Identify the operator's industry/sector exposure from employment
- Add a soft rule to underweight that sector in both core and satellite sleeves
- Consider this when defining the universe and concentration limits

---

## GAP-07: Return Target Calibration

**Severity:** Medium
**Affects:** [02_PORTFOLIO_ARCHITECTURE.md](02_PORTFOLIO_ARCHITECTURE.md)

The 15-25% CAGR target for the satellite sleeve is ambitious relative to base rates for retail systematic traders. Unrealistic expectations lead to system overrides when performance "disappoints" against fantasy benchmarks.

**To resolve:**
- Recalibrate the return table:
  - Conservative: 8-12% satellite
  - Base case: 12-18% satellite
  - Exceptional: 20%+ satellite (not steady-state, but possible in strong trending years)
- Anchor expectations to after-cost, after-tax returns, not gross backtest returns
- Define a "benchmark" to compare against (e.g., buy-and-hold S&P 500) to determine if the system is adding value

---

## GAP-08: Build Phase Psychology -- PARTIALLY RESOLVED

**Severity:** Medium
**Affects:** [01_PHILOSOPHY.md](01_PHILOSOPHY.md), [07_VALIDATION_DEPLOYMENT.md](07_VALIDATION_DEPLOYMENT.md)

The roadmap requires 6-9 months of building before real money is deployed. This is correct but psychologically brutal. The Captain's Oath addresses discipline during trading but not during the build phase, where 90% of system builders quit.

### What's been decided:
- **Agile, pipeline-driven build order.** Don't build all 9 modules upfront. Build what the next bottleneck demands. The validation pipeline dictates the sequence:
  1. Data pipeline (can't do anything without clean data)
  2. Backtest engine (can't validate strategies without it)
  3. First strategy → backtest → iterate
  4. Walk-forward framework (once 1-2 strategies show promise)
  5. Paper trading system (only after 2-3 strategies pass walk-forward)
  6. Risk engine, journal, dashboard (layered in as needed)
- Each completed module produces visible, usable output (charts, metrics, trade logs) -- this provides continuous feedback and kills the "dead zone" feeling.
- Modules like paper trading, execution layer, and dashboard are deferred until they're the actual bottleneck, not built speculatively.

### Still to resolve:
- [ ] Define intermediate milestones with concrete "done" criteria to mark progress
- [ ] Consider a personal accountability mechanism (weekly build log, monthly review)

---

## GAP-09: Disaster Recovery & Operational Resilience

**Severity:** Low (Stage 1), High (Stage 3+)
**Affects:** [05_INFRASTRUCTURE.md](05_INFRASTRUCTURE.md)

No plan for: machine failure, database corruption, data provider API changes, broker API outages.

**To resolve:**
- Define backup strategy for database and configuration (at minimum: git for code, periodic DB export)
- Plan for data provider failover (primary + backup source)
- Define what happens if the system misses a day (catch-up logic vs. skip and wait)
- At Stage 3+, define SLA expectations for uptime and alerting

---

## GAP-10: Survivorship Bias at Lean Budget

**Severity:** Medium
**Affects:** [06_DATA_STRATEGY.md](06_DATA_STRATEGY.md)

The thesis correctly identifies survivorship bias as a risk, but the lean tier data sources (yfinance, Alpaca) do not include delisted stocks. Backtests on survivor-only data overstate performance.

**To resolve:**
- Acknowledge this limitation honestly -- backtests at Stage 1 will have survivorship bias
- Quantify the approximate impact (academic research suggests 1-2% CAGR overstatement)
- Discount backtest results accordingly when evaluating gate criteria
- Plan to upgrade to survivorship-bias-free data (e.g., Norgate) at Stage 2 or when capital justifies the cost
- As a partial mitigation, avoid backtesting on hand-picked "winners" -- use index constituent lists from the backtest start date where possible
