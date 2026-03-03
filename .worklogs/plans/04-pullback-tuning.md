# Plan: Pullback Strategy Tuning

**Status:** PARKED — implement remaining enhancements first (sector limits, volatility adjustment)
**Resume after:** All three risk enhancements are live and a consolidated backtest is run

---

## Context

First full-universe backtest (466 stocks, 2022–2024) produced a near-breakeven result
before enhancements. After trailing stops were added, results regressed — pointing to
parameter issues rather than implementation bugs. These need systematic investigation.

**Baseline (no enhancements):**
- 80 trades, 28.7% win rate, -0.03R expectancy, 0.93 PF, -3.62% return, 16% max DD

**With trailing stops only:**
- 32 trades, 28.1% win rate, -0.086R expectancy, 0.81 PF, -4.51% return, 8.32% max DD

---

## Open Issues

### Issue 1: Kill switch triggering too early (priority: HIGH)
- Trades dropped from 80 → 32 — almost certainly the kill switch halting trading
  mid-backtest, silencing the 2023–2024 period entirely
- Suspect: rolling 20-trade PF < 1.1 threshold is too aggressive for a 28% win-rate
  strategy. At low win rates, 20 trades has very high PF variance.
- **Investigate:** Add kill switch trigger logging to pinpoint exact date/trade it fires
- **Consider:** Increase rolling window (20 → 30 or 40 trades) or lower threshold (1.1 → 1.0)
- **Config:** `config/risk.yaml` → `kill_switches.low_profit_factor`

### Issue 2: Trailing stop too tight at activation (priority: HIGH)
- Avg winner barely moved ($197 → $209) — trailing isn't extending winners meaningfully
- 15.6% day trades: positions hitting 2.5R target then stopped out same/next bar
- Root cause: activation bar is often a big up-day, so `high - 1×ATR` lands close
  to where price will open next day — any reversal hits it immediately
- **Options:**
  - Increase ATR multiple: 1.0 → 1.5 or 2.0 (looser trail)
  - Skip trailing stop check on the activation bar (give it one bar to breathe)
  - Raise `activate_after_r`: 2.5 → 3.0 (activate only on stronger moves)
- **Config:** `config/strategies/pullback/pullback_minimal.yaml` → `exit_rules.trailing`

### Issue 3: 15.6% day trades — compliance flag (priority: MEDIUM)
- 5 of 32 trades had holding_days ≤ 1
- Likely caused by Issue 2 (trailing exits same/next bar after activation)
- Fixing Issue 2 should resolve most of this, but verify after re-run
- PDT rule: 4+ day trades in 5-day window with <$25k account triggers pattern day trader status

### Issue 4: Avg loser increased ($86 → $101) (priority: LOW)
- Unexpected — losers should be fixed by the initial stop (unaffected by trailing)
- Possible explanation: kill switch cut the run short, so the loser sample is skewed
  toward a particularly bad subperiod (e.g., 2022 bear market)
- Revisit after kill switch is tuned and full 3-year run completes

---

## Tuning Sequence (when ready)

1. Add kill switch trigger logging (know exactly when/why it fires)
2. Tune kill switch params (rolling window + threshold) — re-run
3. Tune trailing ATR multiple — re-run
4. Tune `activate_after_r` if day trades still flagged — re-run
5. Document final parameter set with rationale in decisions log

---

## Files

- `config/risk.yaml` — kill switch params
- `config/strategies/pullback/pullback_minimal.yaml` — trailing stop params
- `src/serenity/execution/backtest/engine.py` — trailing stop logic
- `src/serenity/domain/risk/kill_switch.py` — kill switch implementation
