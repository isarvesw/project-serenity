# 02 -- Portfolio Architecture

---

## Structure: Core + Satellite (Alpha)

The portfolio is split into two distinct sleeves, each with its own mandate, time horizon, and return expectations. They operate independently but are managed under a unified risk framework.

```
+----------------------------------------------------+
|              Serenity Portfolio                 |
|                                                    |
|  +---------------------+  +---------------------+ |
|  |       CORE          |  |     SATELLITE        | |
|  |   (Long-Term        |  |   (Systematic        | |
|  |    Investing)        |  |    Trading Alpha)    | |
|  |                     |  |                      | |
|  |  Horizon: 1-3+ yrs  |  |  Horizon: days-mos   | |
|  |  Target: 10-15% CAGR|  |  Target: 15-25% CAGR | |
|  +---------------------+  +---------------------+ |
|                                                    |
|         Combined Target: ~15-20% Total CAGR        |
+----------------------------------------------------+
```

---

## Core Sleeve -- Long-Term Investing

### Mandate
- Buy and hold high-quality equities for capital appreciation and income.
- Act as the portfolio's anchor and wealth compounder.

### Characteristics
| Attribute | Detail |
|-----------|--------|
| Horizon | 1-3+ years |
| Universe | Blue-chip, quality growth stocks |
| Return source | Capital appreciation + dividends |
| Target CAGR | ~10-15% |
| Turnover | Low (quarterly rebalancing at most) |
| Instrument | Equities (common stock) |

### Role in Portfolio
- Provides baseline returns that track or modestly beat the market.
- Low maintenance, low stress.
- Acts as a buffer -- if the satellite sleeve underperforms, the core keeps compounding.

---

## Satellite Sleeve -- Systematic Trading Alpha

### Mandate
- Generate excess returns through rule-based, systematic trading strategies.
- Capture shorter-term market inefficiencies (trend, momentum, breakout).

### Characteristics
| Attribute | Detail |
|-----------|--------|
| Horizon | Days to months (swing + positional) |
| Universe | Broader US equities + options |
| Return source | Price momentum, trend continuation, breakouts |
| Target CAGR | ~15-25% on this sleeve |
| Turnover | Moderate to high |
| Instruments | Equities + Options |

### Role in Portfolio
- The "alpha engine" -- this is where the system's edge lives.
- Higher return potential comes with higher complexity and drawdown risk.
- Fully systematic: rules-driven entries, exits, and sizing.

---

## Return Targets (Combined)

| Scenario | Core Contribution | Satellite Contribution | Blended CAGR |
|----------|-------------------|----------------------|---------------|
| Conservative | 10% | 15% | ~12-13% |
| Base case | 12% | 20% | ~15-17% |
| Optimistic | 15% | 25% | ~18-20% |

These are long-term targets measured over full market cycles (3-5+ years), not short-term expectations.

---

## Allocation (To Be Defined)

Allocation between Core and Satellite will depend on:
- Current capital stage (Stage 1 is heavily research-focused)
- Validated strategy performance
- Risk tolerance at the time of deployment

A reasonable starting split once satellite strategies are validated:
- **60-70% Core / 30-40% Satellite** (conservative)
- **50/50** (balanced)
- **40% Core / 60% Satellite** (aggressive, only after extensive validation)

At Stage 1, the satellite sleeve is effectively 100% paper/backtest -- no real capital deployed to trading strategies until validation criteria are met.

---

## Key Design Decisions

1. **Independence:** Core and Satellite are managed as separate books. A drawdown in satellite does not trigger changes in core, and vice versa.
2. **Unified Risk:** While managed independently, both sleeves report into a single risk dashboard that tracks total portfolio exposure, drawdown, and correlation.
3. **No Cross-Contamination:** Trading strategies do not influence core investment decisions. A stock can exist in both sleeves (long-term hold + short-term swing trade) but the positions are tracked separately.
4. **Satellite Earns Its Allocation:** Capital is moved from core to satellite only when satellite strategies have met validation criteria (see [07_VALIDATION_DEPLOYMENT.md](07_VALIDATION_DEPLOYMENT.md)).
