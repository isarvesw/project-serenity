# Reading Backtest Output

## Equity Curve + Drawdown Chart

### Why drawdown persists on a rising equity curve

Drawdown measures the **decline from the most recent peak**, not from the starting point.

```
Equity:    $10k → $13k → $11.5k → $15k → $13.5k → $17.8k → $15.6k
Drawdown:    0%     0%    -11.5%     0%    -10.0%      0%     -12.4%
```

Every time equity makes a new all-time high, drawdown resets to 0%. The moment it pulls
back from that new peak — even while being far above where it started — it registers as
a drawdown.

So a rising equity curve with persistent drawdown activity is **completely normal and
expected**. It means the system keeps making new highs and then pulling back from them.
A flat drawdown chart would require equity to move in a straight line up — impossible
in practice.

### What to look for in the drawdown chart

- **Depth** — how far do the pullbacks go? (12% on a 1% R system = ~12 consecutive 1R
  losses without a winner, or a few gap-downs. Acceptable at Stage 1 scale.)
- **Duration** — how long does it take to recover to a new high? Short recoveries indicate
  a healthy edge. Long flat periods indicate a struggling system.
- **Shape** — clean V-recoveries are healthy. Staircase-down patterns with no recovery
  are warning signs.

---

## R-Multiple Chart

### What R is

R = your initial risk on a trade: the dollar distance from entry to stop loss.

```
Entry: $100, Stop: $95  →  R = $5

Trade closes at $112.50  →  +$12.50 gain  →  +2.5R
Trade closes at $92.00   →  -$8.00 loss   →  -1.6R
Trade hits stop at $95   →  -$5.00 loss   →  -1.0R  (textbook loss)
```

Every trade outcome expressed as a multiple of initial risk. This normalizes trades of
different position sizes so you can compare them on a level playing field.

### Expectancy

Expectancy (E(R)) = the **average R-multiple across all trades**.

```
E(R) = 2.59  →  on average, each trade returned 2.59× the initial risk
```

With 55 trades at 1% R on $10k (R ≈ $100 each):
`2.59R average × 55 trades × ~$100/R ≈ $14,245 gross — net of losses ≈ $5,914`

### What to look for in the R-multiple chart

- **Winners clustered above +2R** — system is letting winners run (target is 3R)
- **Losers clustered near -1R** — stops are holding; losses not spiraling beyond initial risk
- **Occasional large winners (+5R, +8R+)** — trailing stop catching a trend leg; this is
  what powers expectancy in a positional system. A few outsized winners carry the P&L.
- **Occasional -2R, -3R outliers** — gap-downs through stop or earnings surprises.
  Unavoidable but should be rare. If frequent, review stop placement or earnings avoidance.

---

## Stage 1 framing: equity growth vs. drawdown

**For Stage 1 ($5k–$15k), a rising equity curve is a win even with significant drawdowns.**

The Stage 1 deliverable is:
- Does the model generate positive expectancy?
- Does it behave the way the rules say it should?
- Is the edge real or noise?

A 12% drawdown on a $10k account is ~$1,200 peak-to-trough. Uncomfortable but not
catastrophic — and the learning value exceeds the dollar risk at this scale.

### Why this framing breaks down at later stages

Drawdown has three costs that compound as capital scales:

1. **Psychological** — a 12% drawdown on $500k is $60k. Most people cannot hold
   strategy discipline through that. They override the system, which destroys the edge.

2. **Opportunity cost** — capital sitting in a drawdown isn't compounding. A deeper or
   longer drawdown meaningfully hurts CAGR even if equity eventually recovers.

3. **Ruin risk** — drawdowns can stack before full recovery. 12% + another 12% before
   recovering = down ~22%. Add a third and capital is materially impaired.

### The correct Stage 1 standard

> Positive equity growth + drawdowns within the risk framework = model is behaving
> correctly. Flag drawdown depth and duration for review, but don't let it block learning.

The risk ladder's kill switch (20% DD) is the actual guard rail. As long as the system
didn't trigger kill switch and recovered, the drawdown is volatility of returns —
expected, not alarming.

**The time to get strict about drawdown shape is Stage 2**, when capital is real enough
that psychological and opportunity costs actually bite.
