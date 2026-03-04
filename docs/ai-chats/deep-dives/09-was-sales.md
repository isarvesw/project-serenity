Short answer: **You don’t “apply” the wash sale rule during trading — but your system must be aware of it.**

Wash sale is a **tax accounting rule**, not a trading rule.
The broker tracks it for tax reporting (Form 1099-B), but if you ignore it in strategy design it can distort your **realized P&L and tax treatment**.

Let’s unpack this calmly.

---

# What the Wash Sale Rule Actually Does

A wash sale occurs if you:

1. Sell a security **at a loss**
2. And buy the **same or substantially identical security**
3. Within **30 days before or after the sale**

When that happens:

* The loss is **disallowed for current tax reporting**
* The loss is **added to the cost basis of the new position**

So the loss is **not gone**, just **deferred**.

---

# Example

You buy AAPL at $100.
Sell at $90 → $10 loss.

Then 5 days later you buy AAPL again.

Result:

* The $10 loss cannot be claimed now.
* The $10 is added to the new position’s cost basis.

So if you buy again at $92, your adjusted basis becomes $102.

---

# Does Serenity Need to Manage This?

Yes — but lightly.

For a **swing/positional system** like Serenity, wash sales usually aren't a big operational problem.

They become a problem mainly for:

* High-frequency trading
* Mean reversion systems
* Same-ticker churn

Your pullback strategy with multi-day holds reduces this naturally.

---

# Practical Serenity Approach

You don’t block trades because of wash sale.

But your system should **track it** so your analytics reflect reality.

Two places this matters:

### 1️⃣ Backtesting realism

Backtests often ignore wash sales.

For swing systems this is usually fine, but when you analyze **after-tax returns**, adjustments may be needed.

---

### 2️⃣ Trading journal / accounting

Your system dashboard should track:

* realized gains/losses
* deferred wash losses
* adjusted cost basis

This keeps your **performance reporting honest**.

---

# One Simple Guardrail (Optional)

Some traders add a rule:

> After a stop-loss, avoid re-entering the same ticker for X days.

Example: 10–20 trading days.

This reduces wash-sale frequency and prevents revenge trades.

But this is optional.

Don’t force it unless the data shows heavy churn.

---

# Where Wash Sales Matter Most

Two specific situations:

### December / year-end

Wash sales can defer losses into the next tax year unexpectedly.

### Options on the same stock

Sometimes considered substantially identical depending on structure.

That’s a later concern.

---

# Serenity Philosophy Here

Don’t let tax rules dictate strategy logic.

Strategy first.
Accounting second.

Just **track it properly**.

---

# One important structural question

Will Serenity trade:

A) Individual stocks only
B) Stocks + ETFs
C) Stocks + options

Wash-sale complexity increases significantly in **C**, so the answer affects how much accounting automation you'll need.
