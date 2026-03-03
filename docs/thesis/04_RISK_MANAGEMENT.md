# 04 -- Risk Management

---

## Risk Philosophy

> Compound slowly. Survive always.

Risk management is not a feature of the system -- it *is* the system. Strategies generate signals; risk management determines whether and how much to act on those signals. Without risk discipline, even a positive-expectancy strategy will eventually destroy capital.

---

## The R Framework

**R = the amount of money you are willing to lose on a single trade if it hits its stop.**

R is not position size, percent move, target, or profit. It is strictly **defined downside risk per trade**.

### Why R Exists

- Without R: trades are sized inconsistently, big trades happen emotionally, drawdowns become chaotic
- With R: every trade is normalized, wins and losses become comparable, the equity curve becomes statistically interpretable

### Base R Definition

**1R = 1% of current equity.**

| Portfolio | 1R Value |
|-----------|----------|
| $10,000 | $100 |
| $50,000 | $500 |
| $100,000 | $1,000 |

Every signal is allocated **at most 1R risk**. No exceptions.

### How R Connects to Position Size

Position size is derived from R and stop distance:

```
Entry: $100
Stop:  $95
Risk per share: $5

1R = $1,000
Position size = $1,000 / $5 = 200 shares
```

This ensures every trade has equal risk regardless of stock price or volatility.

### R for Options

Options use the hard premium stop (-35%) to calculate R:

```
Premium: $5.00 per contract ($500 total)
Stop: -35% of premium = $175 risk per contract

1R = $1,000
Position size = $1,000 / $175 ≈ 5 contracts
```

### R-Multiple Tracking

All trade outcomes are recorded as multiples of R:
- A $3,500 profit on a $1,000 risk trade = +3.5R
- A $500 loss on a $1,000 risk trade = -0.5R

Performance becomes scale-independent. Whether the account is $10k or $1M, 3.5R means the same quality trade.

### Expected Value in R

If the system averages +0.4R per trade and takes 200 trades per year:
- Expected annual gain ≈ 80R
- At 1% R on $100k = $80,000 expected gain

This is how systematic traders think -- in R-multiples, not percentages.

---

## Serenity Risk Ladder

The risk ladder has six layers, each building on the previous:

1. Base R definition
2. Portfolio heat cap
3. Cluster control
4. Drawdown throttle
5. Volatility adjustment
6. Recovery protocol

---

## Portfolio Heat

**Portfolio heat = total open risk across all active trades, measured in R.**

If you have 4 open trades each risking 1R, portfolio heat = 4R = 4% exposure. Heat is the maximum you lose if all stops hit simultaneously.

### Why Heat Matters

Markets cluster. When things go wrong:
- Correlations spike
- Stops cascade
- Volatility expands

Without a heat cap, drawdowns accelerate nonlinearly. Heat cap = shock absorber.

### Heat Cap

**Maximum heat = 5R (balanced profile).**

| Max Heat | Risk Profile | Comments |
|----------|-------------|----------|
| 3R | Conservative | Very smooth, slower growth |
| **5R** | **Balanced (default)** | **Strong default for Serenity** |
| 6-8R | Aggressive | Faster growth, sharper drawdowns |
| 10R+ | Dangerous | Correlation will punish you |

At 1R = 1%, max heat = 5R means worst-case cluster loss ≈ -5%.

### Heat ≠ Capital Allocation

Heat measures **downside risk**, not capital deployed. You can deploy a large portion of capital and still have low heat:
- Stock with 3% stop distance, risking 1R = may require 33% of capital in that position
- 3 such trades = 90%+ capital deployed, but heat is only 3R (3%)

Heat caps *loss*, not *capital usage*.

### Heat Naturally Controls Overtrading

If the system fires 12 signals in one day, only the best 5 get filled. You rank signals by quality. This increases system discipline.

---

## Cluster Control

Not all Rs are independent. Five tech breakouts are not five independent risks -- they may behave like 8R during a sector selloff.

### Cluster Guardrails

| Rule | Limit |
|------|-------|
| Max positions per strategy engine | 3 |
| Max positions per sector | 3 |
| Max positions same direction (long/short) | 4 |

This reduces correlated heat without requiring correlation modeling.

---

## Drawdown Throttle

The system does not wait for large drawdowns. It slows itself before spiraling.

### Throttle Levels

| Condition | R per Trade | Max Heat | Action |
|-----------|-------------|----------|--------|
| Normal (0% to -10% DD) | 1% | 5R | Normal operations |
| Moderate (-10% DD) | 0.75% | 4R | Reduced risk, tighter capacity |
| Severe (-15% DD) | 0.5% | 3R | Minimum sizing, preservation mode |

### Why Throttle, Not Halt

Throttling is better than a hard stop because:
- Loss velocity decreases during stress
- Variance compresses
- Recovery probability improves
- The system stays engaged (avoiding "restart" psychology)

### Drawdown Math

| Drawdown | Recovery Needed |
|----------|----------------|
| -5% | +5.3% |
| -10% | +11.1% |
| -15% | +17.6% |
| -20% | +25.0% |
| -30% | +42.9% |

The nonlinear math punishes excess risk. That's why throttling early matters.

---

## Volatility Adjustment Layer

Without predicting regimes, the system adjusts capacity based on observed volatility.

If market volatility (ATR percentile or VIX percentile) > 80th percentile:
- Reduce heat cap by 1R
- Do NOT increase R

We reduce exposure during turbulence. We don't attempt to "capitalize on chaos" aggressively.

This is the "elegant hybrid" approach: regime awareness without regime switching. We adapt risk, not logic.

---

## Recovery Protocol

After drawdown:
- Risk restored **gradually**, not instantly at break-even
- Must make new equity highs before full risk is restored
- Step up one throttle level at a time

This prevents "whipsaw scaling" -- rapidly alternating between throttled and full risk.

---

## Position Sizing

### Per-Trade Risk

All instruments use the same R framework:

| Instrument | Risk Calculation |
|------------|-----------------|
| Stocks | R / (entry - stop) = shares |
| Options | R / (premium x stop%) = contracts |

### Controlled Compounding

Position sizing adjusts with equity, but deliberately -- not reactively.

#### Scale-Up Rules
| Trigger | Action |
|---------|--------|
| Equity grows +20-30% from baseline | Recalculate sizing using new equity base |
| Recalculation frequency | Monthly at most, quarterly preferred |

#### Scale-Down Rules

Handled by the drawdown throttle (see above). The throttle IS the scale-down mechanism.

The asymmetry is intentional: scale down quickly, scale up slowly.

---

## Hybrid Deployment Risk Rules

When stock + options are used on the same signal:

### Normal State
- Total risk per signal = 1R
- Example split: Stock 0.6R + Option 0.4R

### Drawdown State
- Total risk per signal = throttled R
- Options shrink faster than stocks
- Example at -10% DD: Stock 0.5R + Option 0.25R = 0.75R total

Options allocation contracts faster during stress because they carry additional leverage risk. This is elegant convexity control.

### Risk Doctrine (Non-Negotiable)

No matter how many instruments:
- **Risk per signal = fixed R**
- **The market doesn't care how many wrappers you use**
- **Exposure math must stay clean**

---

## Core Performance Metrics

These metrics are tracked continuously for every active strategy and for the portfolio as a whole.

### Primary Metrics

| Metric | Definition | Healthy Range |
|--------|-----------|---------------|
| **Expectancy** | Average R-multiple per trade = (Win% x Avg Win) - (Loss% x Avg Loss) | > 0.2R |
| **Max Drawdown** | Largest peak-to-trough decline | < 20% (strategy), < 15% (portfolio) |
| **Profit Factor** | Gross profits / Gross losses | > 1.3 (solid), > 1.5 (strong) |
| **Regime Consistency** | Does the strategy perform across bull/bear/sideways? | Positive expectancy in at least 2 of 3 regimes |
| **Trade Frequency Stability** | Is the strategy generating trades at a consistent rate? | No prolonged dead periods (>30 days with zero signals) |

### Secondary Metrics

| Metric | Purpose |
|--------|---------|
| Sharpe Ratio | Risk-adjusted return (annualized) |
| Sortino Ratio | Downside-adjusted return |
| Win Rate | Percentage of profitable trades |
| Average Win / Average Loss | Reward-to-risk realized ratio |
| Average Holding Period | Confirms strategy is trading in its intended time horizon |
| Maximum Consecutive Losses | Stress-test for psychological endurance |

---

## Kill Switch Triggers

These are hard rules. When triggered, the strategy is halted -- not tweaked, not "given more time."

| Condition | Action |
|-----------|--------|
| Expectancy turns negative (over rolling 30+ trades) | **Halt strategy.** Review in next quarterly cycle. |
| Drawdown exceeds 1.5x historical max drawdown | **Halt strategy.** Do not resume without full re-validation. |
| Profit factor drops below 1.1 sustained (20+ trades) | **Halt strategy.** Indicates edge is eroding or gone. |

### After a Kill Switch
1. Stop all new entries for the affected strategy.
2. Manage existing positions to exit (do not force-close unless risk demands it).
3. Document what happened in the trade journal.
4. Do not re-enable until a full backtest/walk-forward review is completed in the next quarterly review.

---

## Drawdown Management Protocol

```
Drawdown Level    Action
─────────────────────────────────────────────
  0% - 10%        Normal operations (1R, 5R heat)
 10% - 15%        Throttle: R → 0.75%, heat → 4R
                   Review open positions. Tighten any loose stops.
 15% - 20%        Throttle: R → 0.5%, heat → 3R
                   No new breakout entries (higher risk).
 20% - 25%        Minimum sizing only. Swing strategies only.
                   Mandatory journal review.
 25%+             Full halt of satellite sleeve.
                   Capital preservation mode.
                   Resume only after quarterly review.
─────────────────────────────────────────────
```

### Design Target

Based on risk tolerance assessment:
- **Normal drawdowns:** 8-12%
- **Stress events:** 15-18%
- **Extreme tail:** 20-22% (should require a true market shock)

If you engineer for 20% as normal, you'll occasionally hit 30%. That's how variance works.

### Drawdown Tolerance: Three Dimensions

When assessing drawdown tolerance, consider all three dimensions:

1. **Depth:** How far does equity fall? (20% is tolerable for Serenity)
2. **Duration:** How long does it stay down? (2 months manageable, 12-18 months psychologically harder)
3. **Frequency:** How often does it happen? (Once every 5-7 years is normal, twice a year means system is broken)

**The real test:** Not whether you can tolerate 20%, but whether you can tolerate being underwater at 15% for 8 months without tinkering.

---

## Stress Principle

When stress increases -- whether from drawdown, external life events, or market chaos:

1. **Reduce size.** This is always the correct first action.
2. **Do not increase risk.** Never try to "make it back."
3. **Review quarterly.** Decisions made under stress are almost always wrong.

This is not optional guidance. It is embedded in the system's rules.

### Investor Tolerance vs Trader Tolerance

There is a critical distinction between long-term investor drawdown tolerance and systematic trader drawdown tolerance:

**Investor drawdown (e.g., COVID 2020):**
- Cause is visible (global pandemic, market crash)
- Thesis remains intact (long-term equity growth belief)
- Narrative is understandable
- Recovery expectation is grounded in historical precedent
- **Psychology:** Belief-backed volatility

**Systematic trader drawdown:**
- Cause may be unclear (why are my signals failing?)
- **Psychology:** System doubt, execution doubt, "maybe this doesn't work anymore"
- Self-doubt channels: strategy doubt, signal timing doubt, regime change worry
- **The harder test:** Not a crash, but grindy underperformance for 12 months with no clear reason

The real psychological test for Serenity is not a sharp 20% crash -- it's whether the operator can stay systematic during a slow 12-month underperformance period with no dramatic narrative.

### Behavioral Response During Drawdown

**Most common failure modes:**
- Questioning signals mid-drawdown
- Hesitating on new entries
- Randomly tweaking rules
- Reducing size without following the throttle protocol
- Adding discretionary overrides

**The system's advantage:** Automatic throttling removes the need for discretionary intervention. When you *know* the system automatically reduces risk during stress, you stop feeling the need to intervene manually.

**Discipline preservation:** The throttle IS the intervention. No additional action required.

---

## Risk Ladder Summary

```
1R = 1% of equity (fixed)
     |
     v
Max Heat = 5R (caps worst-case cluster)
     |
     v
Cluster Control (3 per strategy, 3 per sector, 4 same direction)
     |
     v
Drawdown Throttle (automatic R + heat reduction at -10%, -15%)
     |
     v
Volatility Adjustment (reduce heat by 1R when VIX/ATR > 80th pctl)
     |
     v
Recovery Protocol (gradual restoration, new highs required)
```

Everything measurable. Everything bounded.

Risk expands slowly. Risk contracts quickly. Exposure follows equity. Capital survives. Compounding continues.

---

## Further Reading

**See also:**
- [ai-chats/deep-dives/risk.md](../ai-chats/deep-dives/risk.md) for comprehensive deep dive on R framework, portfolio heat, drawdown throttle, and psychological aspects of risk tolerance
- [ai-chats/deep-dives/regime.md](../ai-chats/deep-dives/regime.md) for the regime-agnostic vs regime-specialized architecture decision and rationale
