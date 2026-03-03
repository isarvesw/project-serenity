# Risk Management Module

**Purpose:** Position sizing, heat management, and portfolio-level risk controls — the system's safety net

---

## Components

**engine.py** (246 LOC) — Central 6-step risk evaluation pipeline
- Evaluates every signal through 6 sequential checks
- Returns `RiskDecision(approved, shares, risk_amount, rejection_reason)`
- No signal becomes an order without passing all 6 steps

**exposure.py** (117 LOC) — Portfolio exposure tracking
- Current heat (total open risk in R multiples)
- Cluster analysis (strategy, sector, direction)
- Exposure limits enforcement

**position_sizer.py** (91 LOC) — R-based position sizing
- Formula: `shares = (equity × r_percent) / risk_per_share`
- Where `risk_per_share = entry_price - stop_price`
- Ensures every trade risks the same percentage of equity

**kill_switch.py** (172 LOC) — Three circuit breakers
1. **Negative expectancy:** Halt if rolling 30-trade avg ≤ 0R
2. **Max drawdown:** Halt if DD > 1.5× baseline (15% for Stage 1)
3. **Low profit factor:** Halt if rolling 20-trade PF < 1.1

When triggered, strategy is automatically halted until manual review.

---

## Configuration

See: `config/risk.yaml`

```yaml
risk:
  r_percent: 0.01                    # 1% risk per trade
  max_heat_r: 5.0                    # Max 5R total portfolio heat

  cluster_limits:
    max_per_strategy: 3              # Max 3 positions per strategy
    max_per_sector: 3                # Max 3 positions in same sector
    max_same_direction: 4            # Max 4 long (or 4 short) at once

  drawdown_throttle:
    thresholds:
      - dd_pct: 10                   # At 10% DD
        r_multiplier: 0.75           # reduce R to 0.75%
        heat_multiplier: 0.8         # reduce heat cap to 4R
      - dd_pct: 15
        r_multiplier: 0.5
        heat_multiplier: 0.6
      - dd_pct: 25                   # At 25% DD
        r_multiplier: 0.0            # HALT (0% risk)
        heat_multiplier: 0.0

  kill_switches:
    expectancy:
      enabled: true
      rolling_window: 30             # Last 30 trades
      min_expectancy_r: 0.0          # Halt if avg ≤ 0R

    max_drawdown:
      enabled: true
      max_dd_pct: 15.0               # Halt if DD > 15%

    profit_factor:
      enabled: true
      rolling_window: 20
      min_pf: 1.1                    # Halt if PF < 1.1
```

---

## Tests

See: `tests/risk/`
- `test_engine.py` (18 tests, 86% coverage)
- `test_position_sizer.py`
- `test_exposure.py`
- `test_kill_switch.py`

Tests cover all 6 pipeline steps, drawdown throttling, kill switch triggers.

---

## Usage

```python
from serenity.risk.engine import RiskEngine
from serenity.config.models import RiskConfig
from serenity.core.models import Signal
from serenity.core.enums import Direction

# Initialize
config = RiskConfig(
    r_percent=0.01,
    max_heat_r=5.0,
    # ... (load from YAML)
)
risk_engine = RiskEngine(config)

# Evaluate a signal
signal = Signal(
    symbol="AAPL",
    strategy="pullback",
    direction=Direction.LONG,
    entry_price=150.0,
    stop_price=145.0,  # $5 risk per share
    target_price=160.0,
    signal_date=date.today(),
    strength=SignalStrength.STRONG
)

portfolio_state = {
    "equity": 10000,
    "open_positions": {...},  # Current positions
    "peak_equity": 10500
}

decision = risk_engine.evaluate(signal, portfolio_state)

if decision.approved:
    print(f"Approved: {decision.shares} shares, ${decision.risk_amount:.2f} at risk")
    # Create order with decision.shares
else:
    print(f"Rejected: {decision.rejection_reason}")
```

---

## Architecture

### The 6-Step Pipeline

Every signal passes through all 6 steps in order:

```
Signal arrives
  ↓
Step 1: Kill Switch Check
  │ → Is this strategy halted? (negative expectancy, max DD, low PF)
  │ → If halted: REJECT "Strategy halted by kill switch"
  ↓
Step 2: Drawdown Throttle
  │ → Current drawdown = (peak_equity - current_equity) / peak_equity
  │ → If DD 10-15%: reduce R to 0.75%, heat cap to 4R
  │ → If DD 15-20%: reduce R to 0.5%, heat cap to 3R
  │ → If DD 25%+: HALT (reduce R to 0%, heat cap to 0R)
  ↓
Step 3: Volatility Adjustment
  │ → (No-op in Phase 1 — reserved for future VIX-based adjustments)
  ↓
Step 4: Cluster Limits
  │ → Count current positions by strategy/sector/direction
  │ → If adding this signal would exceed limits: REJECT
  ↓
Step 5: Heat Cap
  │ → Current heat = sum of R at risk in open positions
  │ → New position heat = equity × r_percent (from Step 2)
  │ → If current_heat + new_heat > max_heat_r: REJECT "Heat cap exceeded"
  ↓
Step 6: Position Sizing
  │ → shares = (equity × r_percent) / (entry_price - stop_price)
  │ → Round down to nearest whole share
  ↓
RiskDecision(approved=True, shares=..., risk_amount=...)
```

### Drawdown Throttle Levels

| Drawdown | R per Trade | Max Heat | Action |
|----------|------------|----------|---------|
| 0–10% | 1.0% | 5R | Normal operation |
| 10–15% | 0.75% | 4R | Reduced risk |
| 15–20% | 0.5% | 3R | Defensive mode |
| 20–25% | 0.5% | 3R | Defensive mode |
| 25%+ | 0% | 0R | **HALT** (manual review required) |

**Rationale:** Automatic de-risking prevents catastrophic drawdowns. System protects capital during losing streaks.

### Kill Switch Triggers

Each strategy tracked independently:

1. **Negative Expectancy**
   - Window: Last 30 closed trades
   - Trigger: Average profit per trade ≤ 0R
   - Action: Halt strategy, log event, require manual review

2. **Max Drawdown**
   - Trigger: Strategy drawdown > 15% (1.5× the 10% baseline)
   - Action: Halt strategy immediately
   - Rationale: Strategy may have stopped working (regime shift, broken logic)

3. **Low Profit Factor**
   - Window: Last 20 closed trades
   - Trigger: (Total wins / Total losses) < 1.1
   - Action: Halt strategy
   - Rationale: Barely profitable = not worth the risk

**When halted:** Strategy remains disabled until user reviews trade history, identifies issue, and manually re-enables (or archives strategy).

---

## Related Modules

- **backtest/** — Calls `risk_engine.evaluate()` for every strategy signal
- **strategies/** — Generate signals (unaware of risk constraints)
- **core/** — Uses `Signal`, `Position` models
- **config/** — Loads `RiskConfig` from `config/risk.yaml`
