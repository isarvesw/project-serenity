# Design: Market Regime Filter (Binary Gate)

**Status:** SUPERSEDED — see `design/12-regime-as-risk-modifier.md`
**Superseded by:** D-033 (regime is a risk modifier, not a strategy gate)
**Related plan:** plans/03-multi-strategy-plan.md
**Trace:** `src/serenity/domain/market/regime.py`, `config/strategies/pullback/pullback_minimal.yaml`

> ⚠️ The binary gate model described here (BULL=trade, NEUTRAL/BEAR=skip) is the
> **wrong architecture**. It is implemented in `pullback_minimal.yaml` and must be
> removed. The regime detection logic (`detect_regime()`) is still valid and reused —
> only the application (gate vs risk modifier) changes. See design/12 for the
> correct model.

---

## Problem

A long-only pullback strategy relies on the underlying uptrend resuming after a temporary
dip. In a bear or choppy market, this assumption breaks:

- **Bear market**: "pullbacks" are pauses before the next leg down — catching falling knives
- **Neutral/Choppy**: no directional conviction — pullbacks have no trend to resume into

Evidence: 2022 bear market drove 23% max DD in our first full backtest. SPY was below its
200MA from mid-February 2022 through late 2023 — the strategy was entering longs throughout
this period with no tailwind.

---

## Three-State Regime Model

Two states (bull/bear) is too coarse — a flat 200MA (SPY hovering near it) behaves like
bear for a pullback strategy even if price is technically "above" the MA.

```
Regime      Condition                                          Action
──────────  ─────────────────────────────────────────────────  ──────────
BULL        SPY > 200MA  AND  200MA slope > +threshold        Trade
NEUTRAL     200MA slope within ±threshold                      Skip
BEAR        SPY < 200MA  OR   200MA slope < -threshold         Skip
```

**Slope measurement:**
- Compare 200MA today vs 200MA `slope_period` days ago
- Express as percentage change: `(ma_now - ma_past) / ma_past`
- Threshold of 0.5% over 20 days ≈ roughly 12% annualized MA drift

**Why neutral = skip (same as bear):**
- Pullback strategy thesis: "temporary dip within established uptrend"
- In choppy markets, there is no established uptrend → thesis doesn't hold
- Entering in neutral is pure noise trading

---

## Implementation

### detect_regime() function
```python
# src/serenity/domain/market/regime.py
def detect_regime(spy_df, as_of_date, ma_period=200, slope_period=20, slope_threshold=0.005) -> MarketRegime
```

- Filters SPY data up to as_of_date
- Requires at least `ma_period + slope_period` bars (returns NEUTRAL if insufficient)
- Computes SMA(200), compares current close to MA, computes slope over slope_period

### Integration in PullbackStrategy
- SPY data injected at construction: `PullbackStrategy(config, spy_data=spy_df)`
- Checked at start of `compute_signals()` — one check per day, gates all signals
- Graceful fallback: if spy_data is None, filter is inactive (logs warning)

### Config parameters (pullback_minimal.yaml)
```yaml
use_regime_filter: true
regime_ma_period: 200       # SMA period for SPY
regime_slope_period: 20     # Days to measure slope over
regime_slope_threshold: 0.005  # 0.5% minimum rise to qualify as bull
```

---

## Trade-offs

| Consideration | Impact |
|---|---|
| Misses early bull market entries | SPY 200MA lags price — re-entry signal comes ~2-4 weeks after actual bottom |
| Reduces whipsaw risk | Won't enter on bear market rallies that fail |
| Neutral zone prevents false signals | Flat markets generate pullback setups that go nowhere |
| Slope threshold is tunable | Too tight → misses early trend; too loose → enters choppy markets |

---

## Expected Impact on 2022-2024 Backtest

2022 SPY timeline:
- Feb 2022: SPY drops below 200MA (regime → Bear)
- Full year 2022: mostly below 200MA (strategy sits out)
- Late 2023: 200MA slope turns positive (regime → Bull)

With filter active, expected: fewer trades, smaller max DD, potentially better win rate
(since remaining trades are in favorable conditions).

---

## Future Extensions

1. **VIX overlay**: Bull regime + VIX < 25 → full size. Bull regime + VIX 25-35 → half size.
   Ties into existing VIX volatility adjustment in risk engine.
2. **Sector-level regime**: Check sector ETF (e.g., XLK for tech) instead of SPY for
   sector-specific strategies.
3. **Smooth transition**: Instead of binary on/off, weight position size by regime strength
   (e.g., strong bull → 1.0R, weak bull → 0.5R, neutral → 0.0R).
4. **Multi-regime logging**: Log regime state each day so we can audit which days were
   blocked and verify the filter is working as intended.
