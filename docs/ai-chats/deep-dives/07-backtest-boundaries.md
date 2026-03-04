> what are the things we should we typically test and tune during backtesting and walk forward phases? and also the boundaries- what tuning makes it completely a different strategy?
Excellent question.

This is where most systems quietly mutate into something else without the builder realizing it.

We’ll separate this into two parts:

1. What is legitimate to test and tune
2. What crosses the line into building a different strategy

Because that boundary matters.

---

# PART 1 — What You SHOULD Test & Tune

For a pullback continuation system, tuning should happen only in structural layers.

Think in three buckets:

---

## 1️⃣ Structural Filters (Reasonable to Tune)

These define “what qualifies as trend.”

Examples:

* 100MA vs 150MA
* MA slope threshold
* Minimum higher-high distance
* Minimum lookback window for trend

You can test variations here because you’re refining how you define “trend.”

But the core philosophy remains:
Buy pullbacks in established uptrends.

---

## 2️⃣ Pullback Definition (Reasonable to Tune)

Examples:

* 3–5 red candles vs 3–7
* 3%–6% retracement vs 5%–8%
* Pullback to 20MA vs 30MA

You are refining sensitivity, not changing intent.

Still same strategy.

---

## 3️⃣ Exit Logic (Reasonable Within Bounds)

Examples:

* 2R vs 2.5R target
* 20MA trailing vs swing-low trailing
* Break-even at 1.5R vs 2R

You’re tuning profit capture mechanics.

Still same structural edge.

---

# PART 2 — What Changes the Strategy Entirely

This is critical.

The strategy changes when you modify its core thesis.

---

## 🚫 1️⃣ Switching From Continuation to Reversal

Example:

From:
“Buy pullback in uptrend.”

To:
“Buy oversold condition regardless of trend.”

That’s now mean reversion.
Different regime exposure.
Different distribution.

---

## 🚫 2️⃣ Changing Timeframe Significantly

Daily pullback → Intraday 5-min mean reversion.

That’s a different microstructure.

Different liquidity.
Different noise profile.

Different strategy.

---

## 🚫 3️⃣ Changing Exit Philosophy

From:

Fixed R + light trailing

To:

Long-term MA crossover exit only.

Now you’ve converted it into a trend-following engine.

Different holding period distribution.
Different drawdown profile.

---

## 🚫 4️⃣ Adding Regime-Based Signal Switching

Example:

“In high vol, use breakout logic.
In low vol, use pullback logic.”

Now you’ve built a meta-system.

That’s no longer a single strategy.

---

# The Boundary Test

Ask:

“If I explain this to someone in one sentence, does the sentence change?”

If the sentence changes, the strategy changed.

Example:

Original:
“Buy pullbacks in established uptrends with 1R stop and 2R+ target.”

If tuning still fits that sentence → same strategy.

If you need a new sentence → new strategy.

---

# What Walk-Forward Is Really For

Backtest answers:
“Did this work historically?”

Walk-forward answers:
“Is this robust across regimes?”

During walk-forward you test:

* Stability of expectancy
* Parameter sensitivity
* Drawdown clustering
* Regime degradation
* Equity curve smoothness

You are not optimizing during walk-forward.

You are checking fragility.

---

# The Real Danger

Over-tuning entry sensitivity.

Example:

Testing 3 vs 4 vs 5 red candles,
and picking the one that worked best in 2013–2018.

If performance drops sharply when moving from 4 to 5 candles,
that’s fragile.

You want flat performance plateau.
Not a sharp peak.

---

# Practical Tuning Guidelines for Serenity Phase 1

Allowed to tune:

* Trend lookback length
* Pullback depth threshold
* Target R within small band (1.8–2.5R)
* Trailing type (MA vs structure)

Not allowed to tune:

* Add/remove regime switching logic
* Change thesis
* Add multiple filters until equity curve smooths
* Remove losing trades via hindsight filters

---

# One More Important Principle

You tune for robustness.
Not maximum CAGR.

If 2R gives 18% CAGR
and 2.3R gives 20% CAGR but higher volatility and fragile sensitivity,

You pick 2R.

Stability > optimization.

---

Now let me sharpen this:

If a parameter change improves CAGR by 3% but increases max drawdown by 5%, do you take it?

Your answer tells me whether you’re optimizing for return or resilience.
