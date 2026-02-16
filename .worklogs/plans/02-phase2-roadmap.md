# Phase 2 Roadmap: Validation & Enhancement

**Created:** 2026-02-16 03:15
**Status:** ACTIVE
**Phase 1 Complete:** 2026-02-16 03:00 (230 tests, 80% coverage)

---

## Immediate Priorities (Next 4 Sessions)

### Session 1: First Real Backtest ⭐ **CURRENT**
**Goal:** Validate end-to-end system with real market data

**Tasks:**
1. ✅ Create `scripts/ingest_data.py` - automated data fetching
2. ✅ Ingest 5 symbols, 5 years of historical data (2020-2024)
3. ✅ Run complete backtest via `backtest_run.py`
4. ✅ Generate charts and performance report
5. ✅ Review results, identify issues

**Expected Outcome:** First real backtest results, validation that all components work together.

**Time Estimate:** 1-2 hours

---

### Session 2: Parameter Validation
**Goal:** Validate and document baseline strategy performance

**Tasks:**
1. Fix any issues discovered in Session 1
2. Document SwingTrend baseline performance metrics
3. Test parameter sensitivity (optional sweep)
4. Validate risk management behavior
5. Document findings in `.worklogs/results/`

**Success Criteria:**
- Strategy generates reasonable number of signals (>5 trades)
- Win rate and expectancy align with thesis expectations
- Risk management properly limits exposure
- No critical bugs in execution path

**Time Estimate:** 2 hours

---

### Session 3: Walk-Forward Testing
**Goal:** Validate strategy isn't overfit to historical data

**Tasks:**
1. Write tests for `backtest/walk_forward.py` (currently 0% coverage)
2. Implement walk-forward analysis (train/test splits)
3. Run walk-forward backtest on SwingTrend
4. Compare in-sample vs out-of-sample performance
5. Document parameter stability

**Success Criteria:**
- Walk-forward module has >80% test coverage
- Out-of-sample performance within 20% of in-sample
- No major degradation across time periods

**Time Estimate:** 4 hours

---

### Session 4: Bug Fixes & Documentation
**Goal:** Clean up known issues and document the system

**Tasks:**
1. Fix universe builder bug (2 skipped tests)
2. Verify all 233 tests pass (0 skipped)
3. Create comprehensive README.md
4. Document CLI usage and configuration
5. Add code examples

**Success Criteria:**
- 233/233 tests passing
- Clear documentation for new users
- Configuration guide complete

**Time Estimate:** 3 hours

---

## Short-Term Goals (Weeks 2-4)

### 5. Implement Second Strategy
**Priority:** HIGH
**Options:**
- Breakout strategy (config exists)
- Mean Reversion strategy
- Hybrid approach

**Why:** Diversification, validate framework flexibility

**Time Estimate:** 6-8 hours

---

### 6. Enhanced Analytics
**Priority:** MEDIUM

**Features:**
- Additional chart types (underwater, rolling metrics)
- Monthly/yearly breakdown tables
- Drawdown analysis by trade
- Trade analysis (by symbol, duration, strategy)
- Optional: Streamlit dashboard

**Time Estimate:** 4-6 hours

---

### 7. Parameter Optimization
**Priority:** MEDIUM

**Features:**
- Grid search implementation
- Walk-forward optimization
- Cross-validation
- Overfitting detection
- Parameter sensitivity visualization

**Time Estimate:** 8 hours

---

## Medium-Term Goals (Month 2)

### 8. Live Paper Trading
**Priority:** HIGH (for production readiness)

**Tasks:**
- Set up live data feed (Alpaca/IB)
- Implement real-time signal generation
- Create paper trading execution
- Add monitoring and alerts
- Run for 1-3 months before live

**Success Criteria:**
- System runs autonomously
- Generates and executes signals in real-time
- No crashes or errors
- Performance matches backtest expectations

**Time Estimate:** 12-16 hours

---

### 9. Multi-Strategy Portfolio
**Priority:** LOW (after 2+ strategies exist)

**Features:**
- Portfolio-level risk management
- Strategy allocation optimization
- Correlation analysis
- Dynamic position sizing

**Time Estimate:** 10 hours

---

## Long-Term Vision (Quarter 2)

### 10. Production Infrastructure
- Database migration (SQLite → PostgreSQL)
- Cloud deployment (AWS/GCP)
- Scheduling automation (Airflow/Prefect)
- Monitoring and alerting
- Performance optimization

### 11. Options Strategies
- Options data integration
- Vertical spreads implementation
- Covered calls / protective puts
- Options-specific risk management

### 12. Advanced Features
- Machine learning signal filters
- Regime detection
- Adaptive parameter tuning
- Risk factor decomposition

---

## Known Issues (Technical Debt)

### From Phase 1:
1. **Universe Builder Bug** - `build_from_available()` filters incorrectly (2 tests skipped)
   - Priority: HIGH
   - Impact: Universe filtering may not work as expected
   - Fix: Session 4

2. **Walk-Forward Testing** - Code exists but 0% coverage
   - Priority: HIGH
   - Impact: Can't validate out-of-sample performance
   - Fix: Session 3

3. **Resource Warnings** - SQLite connections not closed in tests
   - Priority: LOW
   - Impact: None (cosmetic warnings only)
   - Fix: Later cleanup pass

4. **Config Loader Coverage** - Only 21% tested
   - Priority: LOW
   - Impact: Simple YAML loading, low risk
   - Fix: If time permits

---

## Success Metrics

### Phase 2 Exit Criteria:
1. ✅ At least 1 real backtest run successfully
2. ✅ Walk-forward validation complete (>80% coverage)
3. ✅ Second strategy implemented
4. ✅ Baseline performance documented
5. ✅ All known bugs fixed (0 skipped tests)
6. ✅ User documentation complete

### Performance Targets (from thesis):
- **Win Rate:** 50-60% (SwingTrend momentum strategy)
- **Expectancy:** >0.3R per trade
- **Max Drawdown:** <20%
- **Sharpe Ratio:** >1.0 (annualized)
- **Trade Frequency:** 10-30 trades/year (per symbol)

---

## Decision Points

**After Session 1:**
- If backtest reveals major issues → fix before proceeding
- If no signals generated → adjust parameters or symbols
- If performance far from expectations → revisit strategy logic

**After Session 3:**
- If walk-forward shows degradation → parameter optimization needed
- If out-of-sample good → proceed to second strategy
- If unstable → more research/tuning required

**After Session 4:**
- Choose Path A (more strategies), Path B (paper trading), or Path C (optimization)

---

## Resources Needed

### Data:
- Historical daily bars (2020-2024): yfinance ✅
- Broader universe (50-100 symbols): yfinance ✅
- Live data feed (future): Alpaca/IB/Polygon

### Infrastructure:
- Local development: Current setup ✅
- Cloud (future): AWS/GCP/Digital Ocean
- Database (future): PostgreSQL

### Tools:
- Backtesting: Complete ✅
- Analytics: Basic (enhancement needed)
- Monitoring: None (needed for live)

---

## Notes

- Phase 1 took ~4 sessions (test writing)
- Phase 2 immediate priorities: ~4 sessions
- Total to production-ready: ~8-12 sessions
- Target: Live paper trading by end of Month 2

---

**Status:** Starting Session 1 - First Real Backtest
**Next Checkpoint:** After completing Session 1 tasks
