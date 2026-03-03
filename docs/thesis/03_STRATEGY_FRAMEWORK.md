# 03 -- Strategy Framework

---

## Strategy Design Philosophy

> Explore broadly. Deploy narrowly.

The system is designed to research and backtest many strategy ideas but only deploy a small number of validated, complementary strategies in production. The goal is 3-6 live strategies maximum, chosen for:
- Different market behaviors captured
- Low correlation with each other
- Robustness across market regimes

All strategies are **regime-agnostic** by design. Rather than detecting market regimes and switching strategies, Serenity adapts *risk exposure* through a risk-adaptive overlay (see [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md)). This keeps architecture simple, reduces overfitting risk, and aligns with the "calm execution" philosophy.

### Design Constraints

Each engine should have:
- 3-5 core parameters maximum
- No optimization beyond ranges
- Stability across parameter variations (plateau behavior)

If MA 50 works but MA 48 fails, the strategy is fragile. We want broad parameter plateaus, not fragile optima.

### The Boundary Test (Anti-Mutation Principle)

**Critical question:** "If I explain this strategy to someone in one sentence, does the sentence change after tuning?"

If the sentence changes, you've built a different strategy -- not refined the original one.

**Example:**
- Original: "Buy pullbacks in established uptrends with 1R stop and 2R+ target."
- After tuning: Still fits that sentence → Same strategy
- After tuning: Requires new sentence → New strategy (archive and start fresh)

**What's legitimate to tune:**
- Structural filters (trend definition: 100MA vs 150MA, MA slope threshold)
- Pullback definition (3-5 red candles vs 3-7, retracement depth ranges)
- Exit mechanics within bounds (2R vs 2.5R target, trailing stop type)

**What crosses the line:**
- Switching from continuation to reversal logic
- Changing timeframe significantly (daily → intraday)
- Changing exit philosophy (fixed R → long-term MA exit only)
- Adding regime-based signal switching

**Tuning philosophy:** Tune for robustness, not maximum CAGR. If 2R gives 18% CAGR and 2.3R gives 20% CAGR but higher volatility and fragile sensitivity, choose 2R. Stability > optimization.

---

## Market Behaviors Covered

Every strategy in Serenity must target one of these market behaviors:

| Behavior | Description | When It Works |
|----------|-------------|---------------|
| **Trend Continuation** | Entering established trends after pullbacks | Trending markets with momentum |
| **Long-Term Trend Following** | Riding major multi-week/month moves | Strong directional markets |
| **Breakout / Volatility Expansion** | Capturing moves as price breaks out of ranges | After consolidation, at inflection points |

**Defensive / Regime Awareness** is not a separate strategy -- it is handled by the risk overlay (portfolio heat reduction, drawdown throttle, volatility adjustment). See [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md).

---

## Deployment Targets

| Category | Count | Purpose |
|----------|-------|---------|
| Core strategies | 2-3 | Primary alpha generators, always active |
| Optional satellite | 1-2 | Regime-dependent or experimental |
| **Total maximum** | **3-6** | Manageable complexity ceiling |

Adding a strategy has a cost: monitoring, infrastructure, cognitive load. Each addition must provide diversification or return that justifies the overhead.

### Capital Allocation (Default)

| Engine | Allocation | Role |
|--------|-----------|------|
| Swing Trend Continuation | 50% | Core workhorse |
| Positional Trend Following | 30% | Wealth builder |
| Breakout Volatility Expansion | 20% | Momentum accelerator |

Adjust based on observed stability and strategy performance.

---

## Time Horizons

### What We Avoid
- **Scalping:** Sub-minute to minute trades. Requires co-location, ultra-low latency, and competes against HFT firms.
- **High-frequency intraday:** Requires real-time tick data, fast execution infrastructure, and does not suit the lean budget or "calm execution" philosophy.

### What We Focus On

| Horizon | Holding Period | Trade Frequency | Suitability |
|---------|---------------|-----------------|-------------|
| **Swing Trading** | 2-15 days | Several per week | Primary focus for satellite |
| **Positional Trading** | 2 weeks - 3 months | Few per month | Secondary focus, larger moves |
| **Long-Term Investing** | 1-3+ years | Quarterly rebalance | Core sleeve |

Swing and positional trading are the sweet spot: long enough to avoid noise and execution costs, short enough to compound opportunities over a year.

---

## Engine Specifications

### Engine 1: Swing Trend Continuation (Core Workhorse)

**Objective:** Capture multi-day continuation moves inside established trends.

#### Universe

- Market cap > $2B
- Average daily volume > 1M shares
- Price > $10
- Rebalanced monthly
- Optional: relative strength > index

#### Setup (Trend Filter)

Stock must be:
- Above 50 MA
- 50 MA sloping upward
- ADX > 20 (optional but helpful)

We want trend presence, not chop.

#### Entry Logic (Pullback)

Trigger when:
- Price pulls back to 20 MA
- RSI between 40-50
- Bullish reversal candle OR break of prior day high

#### Stop Logic

- Primary: 1.2x ATR below entry
- Alternative: below recent swing low
- No fixed percentage stops

#### Exit Logic (Middle Ground Model)

**Step 1: Fixed Target at 2R**
- When price reaches 2R: move stop to breakeven OR lock 1R profit (trailing stop to +1R)
- Keep position whole (no scaling out)

**Step 2: Let It Run With Soft Trail**
- After 2R: trail using 20-day MA OR previous swing low
- This provides:
  - Predictable base payoff (2R floor)
  - Occasional larger extensions (3R+)
  - Controlled downside
  - Moderate win rate (48-58%)

**Why this works:** Pure 2R hard exit caps upside too tightly. Pure trailing drops win rate and increases variance. The middle ground gives predictable base returns with room for larger wins.

**Important:** Never adjust target based on "market feels strong" or "this one looks big." Middle ground only works if consistent.

#### Expected Profile

| Metric | Expected Range |
|--------|---------------|
| Win rate | 50-60% |
| R-multiple | 2-3R |
| Drawdown | Moderate |
| Best in | Trending markets |
| Struggles in | Sideways chop |

#### Failure Mode

Extended range-bound market. Mitigated by ADX threshold and volatility filter.

---

### Engine 2: Positional Trend Following (Wealth Builder)

**Objective:** Capture large institutional trends lasting weeks to months.

#### Universe

- Market cap > $5B
- Strong relative strength
- Price > 200 MA

#### Setup

- Price above 100 MA
- 100 MA sloping upward
- Breakout above 50-day high

#### Entry Logic

Buy breakout close above 50-day high.

#### Stop Logic

- Primary: 2x ATR
- Alternative: break below 50 MA
- Wide stops by design

#### Exit Logic

No fixed target. Exit on:
- Trend break
- 2-week low break
- MA violation

Let large trends compound.

#### Expected Profile

| Metric | Expected Range |
|--------|---------------|
| Win rate | 35-50% |
| Big winners | 5R+ |
| Holding period | Long |
| Trade frequency | Lower |

#### Failure Mode

Whipsaws during volatile transitions. Mitigated by position sizing discipline and wide stops.

---

### Engine 3: Breakout Volatility Expansion (Momentum Accelerator)

**Objective:** Capture explosive post-compression moves.

#### Universe

- Higher beta stocks
- ATR percentile > 60%
- Volume surge potential

#### Setup

- Bollinger Band squeeze
- ATR at 3-month low
- Range contraction (tight daily candles)

#### Entry Logic

Breakout above consolidation high with volume > 1.5x average.

#### Stop Logic

- Primary: inside prior range (failed breakout = immediate exit)
- Alternative: 1.3x ATR

#### Exit Logic

- Partial exit (50%) at 2R
- Trail remainder aggressively

#### Expected Profile

| Metric | Expected Range |
|--------|---------------|
| Win rate | 35-50% |
| Skew | Large (big winners offset frequent small losses) |
| Best in | High volatility environments |
| Struggles in | Dull, low-volatility markets |

#### Failure Mode

Persistent low-volatility environment with no breakout follow-through. Mitigated by ATR and Bollinger Band filters.

---

## Why These Three Together

| Market Behavior | Engine |
|-----------------|--------|
| Established trends | Swing Trend Continuation |
| Long macro trends | Positional Trend Following |
| Volatility expansion | Breakout |

All regime-agnostic. No explicit regime detection required.

---

## Exit Rules -- Universal

- **Never move a stop loss further from entry** (i.e., never widen risk after entry).
- **R-multiple tracking:** Every trade's outcome is recorded as a multiple of initial risk (R). See [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md) for R definition.
- **Maximum open positions:** Governed by portfolio heat cap (see [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md)).

### Win Rate vs Expectancy

Win rate alone is meaningless without R-multiple context.

**Example comparison:**
- **System A:** 70% win rate, avg win 0.5R, avg loss 1R → Expectancy = 0.05R (barely profitable)
- **System B:** 45% win rate, avg win 2.5R, avg loss 1R → Expectancy = 0.575R (strong)

System B wins massively long-term but feels psychologically worse due to more frequent losses.

**For sub-50% win rate to work:** Average win must be significantly larger than average loss. The exit-to-stop ratio must be >1, ideally >2.

**Serenity target:** Don't optimize for win rate. Design for positive expectancy, controlled drawdown, and stable R-distribution. Win rate becomes an output, not a design goal.

**Healthy range for pullback systems:** 48-58% win rate with 1.5-3R average wins.

---

## Instrument Layer Architecture

> The engine generates the signal. The instrument expresses the risk.

Serenity does **not** build separate "option strategies." It builds price-based engines and then decides whether to deploy via stock or options. The signal logic does NOT change -- only the execution wrapper changes.

```
Signal Engine
     |
     v
Risk Model (1R calculation)
     |
     v
Instrument Layer:
  - Stock executor
  - Option executor (with eligibility filter)
```

### Signal Output

Each engine outputs:
- Direction (long/short)
- Entry price
- Stop level
- Expected holding time
- Volatility context

From that, compute: risk per share, target R-multiple, trade duration expectation. Then choose instrument.

### Instrument Suitability by Engine

| Engine | Stocks | Options | Default Instrument | Notes |
|--------|--------|---------|-------------------|-------|
| Swing | Excellent | Excellent | Both eligible | Best crossover engine |
| Positional | Excellent | Moderate | Stocks preferred | Theta decay hurts long holds |
| Breakout | Good | Excellent | Options preferred | IV expansion amplifies returns |

### Predefined Instrument Mapping (Phase 1)

Start with predefined mapping, no dynamic switching:
- **Swing** -> Options (30-60 DTE, 0.6-0.75 delta) or Stocks
- **Positional** -> Stocks
- **Breakout** -> Options

Later (Year 2+), add simple instrument rules like: "If IV percentile > 80, use stock instead of option."

---

## Options Eligibility Filter

All option trades must first pass the stock signal quality check. Then additional filters:

| Filter | Rule |
|--------|------|
| Stock signal valid | Prerequisite -- options never trade without a valid stock signal |
| Expected move | Must exceed 2x option break-even |
| DTE sufficient | Must cover expected holding time with buffer |
| IV percentile | Not at extreme high (unless breakout engine) |

If any filter fails, deploy via stock only.

**Key principle:** Signal quality first. Instrument suitability second. Never design signals around option behavior (e.g., "IV looks good, let me find a signal" -- NO).

---

## Hybrid Deployment (Stock + Options on Same Signal)

A single signal can be expressed through both stock and options, but total risk must remain within 1R budget.

### Correct Approach

Signal fires -> allocate the **1R risk budget** across instruments:
- 0.6R stock + 0.4R option = 1R total
- 1R stock + 0R option = 1R total
- 0R stock + 1R option = 1R total

**Never** size both at full 1R each -- that doubles exposure.

### When Hybrid Makes Sense

Best for swing setups where:
- Direction confidence is high
- Expected move is moderate
- Volatility is neutral
- Liquidity is strong

Stock provides stability, option provides convexity kicker.

### Instrument Control Switch

Each engine has a configurable control switch for instrument deployment:
- Stocks only
- Options only
- Hybrid (with R-split configuration)

This allows building and testing the full setup upfront, then gradually enabling options in a controlled manner as comfort and experience grow.

### Phased Rollout

- **Phase 1:** Build and validate engines on stocks only (cleaner data, simpler modeling)
- **Phase 2:** Introduce option layer with strict eligibility filter and -35% hard stop
- **Phase 3:** Allow hybrid deployment, capped at 1R total risk per signal

---

## Options Playbook

Options are an alternative instrument for the same strategies -- not a separate strategy class.

### Default Parameters

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| **Delta** | 0.60 - 0.75 | High delta = stock-like behavior, less theta decay drag |
| **Stop Loss** | -30% to -40% of premium (-35% standard) | Hard premium stop prevents total loss of position |

### DTE (Days to Expiration) by Strategy

| Strategy | DTE Range | Rationale |
|----------|-----------|-----------|
| Swing | 30-60 days | Enough time for the trade to work without severe theta |
| Breakout | 20-45 days | Shorter holds, but need buffer for breakout development |
| Positional | 60-120 days | Long holds require more DTE runway |

### Exit Rules by Strategy

#### Swing Options
| Action | Trigger |
|--------|---------|
| Partial exit (50%) | +40% to +60% premium gain |
| Trail remainder | Time-based or underlying trailing stop |

#### Breakout Options
| Action | Trigger |
|--------|---------|
| Partial exit (50%) | +60% to +80% premium gain |
| Trail remainder | Tight trailing based on underlying breakout health |

#### Positional Options
| Action | Trigger |
|--------|---------|
| Partial exit (50%) | +50% to +70% premium gain |
| Full exit | Trend break in underlying, or 30% retrace from peak premium |

### Options Risk Rules
- **No naked selling:** All options positions are long calls or long puts (directional).
- **Roll policy:** If a position is profitable but approaching expiration with trend intact, roll to a further-dated contract before reaching 14 DTE.
- **During drawdown:** Options allocation shrinks faster than stocks (see [04_RISK_MANAGEMENT.md](04_RISK_MANAGEMENT.md)).

---

## Strategy Development Process

For each strategy bucket, the development process follows:

```
1. Hypothesis  -->  What market behavior are we capturing?
2. Rules       -->  Define entry, exit, filters in plain language
3. Backtest    -->  Test across multiple regimes (bull, bear, sideways)
4. Refine      -->  Adjust only if backed by statistical evidence, not curve-fitting
5. Validate    -->  Walk-forward + paper trading (see 07_VALIDATION_DEPLOYMENT.md)
6. Deploy      -->  Small capital, monitor metrics
```

Strategies that do not survive steps 3-5 are archived, not forced into production.

**Anti-curve-fitting rule:** If you're still tuning parameters after 8 weeks, you're probably curve-fitting. Simplify or discard.

**See also:**
- [ai-chats/deep-dives/backtest-boundaries.md](../ai-chats/deep-dives/backtest-boundaries.md) for detailed discussion on what constitutes legitimate tuning vs. strategy mutation
- [ai-chats/deep-dives/strategies.md](../ai-chats/deep-dives/strategies.md) and [strategies-2.md](../ai-chats/deep-dives/strategies-2.md) for full engine specification discussions
- [ai-chats/deep-dives/stop-exit-indicators.md](../ai-chats/deep-dives/stop-exit-indicators.md) for detailed exit logic design exploration

---

## Strategy Correlation & Portfolio Effect

When selecting strategies for live deployment, prefer combinations where:
- Strategies perform well in *different* market conditions
- Drawdown periods do not overlap significantly
- Combined equity curve is smoother than any individual strategy

A simple correlation matrix of strategy returns (from backtest) should be reviewed before committing to a multi-strategy portfolio.
