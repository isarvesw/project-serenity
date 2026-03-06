"""Event-driven backtest engine."""

from __future__ import annotations

import bisect
import logging
import uuid
from dataclasses import dataclass, field, replace
from datetime import date

import numpy as np
import pandas as pd

from serenity.execution.backtest.metrics import MetricsCalculator, PerformanceMetrics
from serenity.execution.backtest.simulator import FillResult, FillSimulator
from serenity.config.models import BacktestConfig, RiskConfig, TrailingConfig
from serenity.core.enums import Direction, ExitReason, OrderType, PositionStatus
from serenity.core.models import Order, Position, Signal, Trade
from serenity.core.time_utils import get_trading_days
from serenity.domain import RiskEngine
from serenity.domain import Strategy
from serenity.domain.market.regime import detect_regime
from serenity.domain.risk.wash_sale import WashSaleTracker

logger = logging.getLogger(__name__)

# Module-level preprocessing cache: keyed on id(data) to avoid re-processing
# the same dataset across multiple engine.run() calls (e.g. grid sweeps).
_PREPROCESS_CACHE: dict[int, tuple] = {}


@dataclass
class PortfolioState:
    """Tracks the current state of the backtest portfolio."""

    equity: float
    cash: float
    open_positions: dict[str, Position] = field(default_factory=dict)
    closed_trades: list[Trade] = field(default_factory=list)
    equity_curve: list[dict] = field(default_factory=list)
    pending_orders: list[Order] = field(default_factory=list)

    @property
    def peak_equity(self) -> float:
        if not self.equity_curve:
            return self.equity
        return max(row["equity"] for row in self.equity_curve)


class BacktestEngine:
    """Event-driven backtest loop.

    For each date:
    1. Check exits (stops, targets, trailing) for open positions
    2. Run each strategy's compute_signals()
    3. Evaluate signals through RiskEngine
    4. Simulate fills for approved orders (next bar open + slippage)
    5. Update portfolio state
    6. Record daily snapshot
    """

    def __init__(
        self,
        strategies: list[Strategy],
        risk_engine: RiskEngine,
        fill_simulator: FillSimulator,
        initial_equity: float = 10000.0,
        track_wash_sales: bool = True,
    ):
        self._strategies = strategies
        self._risk_engine = risk_engine
        self._simulator = fill_simulator
        self._initial_equity = initial_equity
        self._wash_sale_tracker: WashSaleTracker | None = (
            WashSaleTracker() if track_wash_sales else None
        )

        # Index trailing configs by strategy name for fast lookup in _check_exits.
        # Only included if use_trailing_stop is True in the strategy config.
        self._trailing_configs: dict[str, TrailingConfig] = {}
        for s in strategies:
            cfg = getattr(s, "_config", None)
            if cfg and hasattr(cfg, "exit_rules") and cfg.exit_rules.use_trailing_stop:
                self._trailing_configs[s.name()] = cfg.exit_rules.trailing

    def run(
        self,
        data: dict[str, pd.DataFrame],
        start_date: date,
        end_date: date,
        vix_data: pd.DataFrame | None = None,
        spy_data: pd.DataFrame | None = None,
    ) -> BacktestResult:
        """Run a complete backtest.

        Args:
            data: {symbol: DataFrame} with OHLCV data.
            start_date: First date of backtest.
            end_date: Last date of backtest.
            vix_data: Optional VIX DataFrame (columns: date, close). When
                provided, the risk engine's update_vix() is called each day
                so Step 3 (volatility adjustment) is active.
            spy_data: Optional SPY DataFrame (columns: date, close, ...).
                When provided AND risk engine has regime_adjustment configured,
                detect_regime() is called daily and risk engine's update_regime()
                is invoked so regime-based scaling is active.
        """
        portfolio = PortfolioState(
            equity=self._initial_equity,
            cash=self._initial_equity,
        )

        trading_days = get_trading_days(start_date, end_date)
        if not trading_days:
            logger.warning("No trading days in date range")
            return self._build_result(portfolio)

        # Pre-process data once: convert dates, sort, and build bisect index.
        # Cached by id(data) so grid sweeps sharing the same dataset skip this step.
        cache_key = id(data)
        if cache_key not in _PREPROCESS_CACHE:
            data_sorted: dict[str, pd.DataFrame] = {}
            data_date_lists: dict[str, list] = {}
            data_by_date: dict[str, dict[date, dict]] = {}
            for symbol, df in data.items():
                df = df.copy()
                df["date"] = pd.to_datetime(df["date"]).dt.date
                df = df.sort_values("date").reset_index(drop=True)
                data_sorted[symbol] = df
                data_date_lists[symbol] = df["date"].tolist()
                data_by_date[symbol] = df.set_index("date").to_dict("index")
            _PREPROCESS_CACHE[cache_key] = (data_sorted, data_date_lists, data_by_date)
        else:
            data_sorted, data_date_lists, data_by_date = _PREPROCESS_CACHE[cache_key]

        # Pre-index VIX by date for fast daily lookup; build series for regime detection
        vix_by_date: dict[date, float] = {}
        vix_series_for_regime: pd.Series | None = None
        if vix_data is not None and not vix_data.empty:
            vix_df = vix_data.copy()
            vix_df["date"] = pd.to_datetime(vix_df["date"]).dt.date
            vix_by_date = dict(zip(vix_df["date"], vix_df["close"].astype(float)))
            # Series with Timestamp index for regime percentile calculation
            vix_series_for_regime = pd.Series(
                vix_df["close"].values,
                index=pd.to_datetime(vix_df["date"]),
            )

        # Normalize SPY data for regime detection (only used when regime_adjustment configured)
        spy_df_normalized: pd.DataFrame | None = None
        regime_active = (
            spy_data is not None
            and not spy_data.empty
            and self._risk_engine._config.regime_adjustment is not None
        )
        if regime_active:
            spy_df_normalized = spy_data.copy()
            spy_df_normalized["date"] = pd.to_datetime(spy_df_normalized["date"]).dt.date

        logger.info(
            f"Backtest: {start_date} to {end_date}, "
            f"{len(trading_days)} trading days, {len(data)} symbols"
        )

        for i, current_date in enumerate(trading_days):
            # 0. Daily risk engine updates: VIX, regime.
            if current_date in vix_by_date:
                self._risk_engine.update_vix(vix_by_date[current_date])
            if regime_active and spy_df_normalized is not None:
                use_4stage = any(s.use_4stage_regime() for s in self._strategies)
                regime = detect_regime(
                    spy_df_normalized, current_date,
                    short_ma_period=50 if use_4stage else None,
                    vix_series=vix_series_for_regime,
                )
                self._risk_engine.update_regime(regime)
                for strategy in self._strategies:
                    strategy.set_regime(regime)

            # 1. Check exits for open positions
            self._check_exits(portfolio, data_by_date, current_date)

            # 2. Fill pending orders from previous day's signals
            if portfolio.pending_orders and i > 0:
                self._fill_pending_orders(portfolio, data_by_date, current_date)

            # 3. Run strategies to generate new signals
            # Build data slices up to current date for each symbol
            data_slice = self._get_data_slice(data_sorted, data_date_lists, current_date)
            new_signals: list[Signal] = []
            for strategy in self._strategies:
                try:
                    signals = strategy.compute_signals(data_slice, current_date)
                    new_signals.extend(signals)
                except Exception as e:
                    logger.error(f"Strategy {strategy.name()} error on {current_date}: {e}")

            # 4. Evaluate signals through risk engine
            portfolio.pending_orders.clear()
            for signal in new_signals:
                # Skip if we already have a position in this symbol
                if signal.symbol in portfolio.open_positions:
                    continue

                # Wash sale warning (non-blocking — tracking only)
                if self._wash_sale_tracker is not None:
                    is_wash_sale, ws_msg = self._wash_sale_tracker.check(
                        signal.symbol, current_date
                    )
                    if is_wash_sale:
                        logger.warning(ws_msg)

                decision = self._risk_engine.evaluate(signal)
                if decision.approved:
                    order = Order(
                        order_id=str(uuid.uuid4())[:8],
                        signal=signal,
                        shares=decision.shares,
                        order_type=OrderType.MARKET,
                        risk_amount=decision.risk_amount,
                    )
                    portfolio.pending_orders.append(order)

            # 5. Record daily snapshot
            position_value = self._calculate_position_value(
                portfolio.open_positions, data_by_date, current_date
            )
            portfolio.equity = portfolio.cash + position_value
            self._risk_engine.update_equity(portfolio.equity)

            portfolio.equity_curve.append({
                "date": current_date,
                "equity": portfolio.equity,
                "cash": portfolio.cash,
                "positions": len(portfolio.open_positions),
            })

        logger.info(
            f"Backtest complete: {len(portfolio.closed_trades)} trades, "
            f"final equity: ${portfolio.equity:,.2f}"
        )
        return self._build_result(portfolio)

    def _check_exits(
        self,
        portfolio: PortfolioState,
        data_by_date: dict[str, dict[date, dict]],
        current_date: date,
    ) -> None:
        """Check stop, target, and trailing stop exits.

        Two-phase exit logic:
          Phase 1 (fixed): fixed stop below entry, fixed target above.
          Phase 2 (trailing): activated when price crosses activate_after_r.
            The target becomes a trigger — position stays open and trails
            until the moving stop is hit.
        """
        to_close: list[tuple[str, ExitReason, float]] = []
        to_update: list[tuple[str, float]] = []  # (pos_id, new_current_stop)

        for pos_id, position in portfolio.open_positions.items():
            symbol_data = data_by_date.get(position.symbol, {})
            bar = symbol_data.get(current_date)
            if bar is None:
                continue

            low = float(bar["low"])
            high = float(bar["high"])
            effective_stop = position.current_stop if position.current_stop is not None else position.stop_price
            trailing_active = (
                position.current_stop is not None
                and position.current_stop > position.stop_price
            )

            if position.direction == Direction.LONG:
                if trailing_active:
                    # Phase 2: update trailing stop, check if hit
                    trailing_cfg = self._trailing_configs.get(position.strategy)
                    atr = self._compute_atr(symbol_data, current_date)
                    atr_mult = trailing_cfg.atr_multiple if trailing_cfg else 1.0
                    new_stop = high - atr_mult * atr if atr > 0 else effective_stop
                    new_stop = max(new_stop, effective_stop)  # only ratchet up

                    if low <= new_stop:
                        to_close.append((pos_id, ExitReason.TRAILING_STOP, new_stop))
                    else:
                        to_update.append((pos_id, new_stop))
                else:
                    # Phase 1: fixed stop and target
                    if low <= effective_stop:
                        to_close.append((pos_id, ExitReason.STOP_HIT, effective_stop))
                        continue

                    if position.target_price and high >= position.target_price:
                        trailing_cfg = self._trailing_configs.get(position.strategy)
                        if trailing_cfg:
                            # Activate trailing — target is a trigger, not a close
                            atr = self._compute_atr(symbol_data, current_date)
                            init_stop = high - trailing_cfg.atr_multiple * atr if atr > 0 else effective_stop
                            init_stop = max(init_stop, effective_stop)
                            to_update.append((pos_id, init_stop))
                            logger.debug(
                                "Trailing activated [%s %s]: stop %.2f → %.2f",
                                position.strategy, position.symbol, effective_stop, init_stop,
                            )
                        else:
                            to_close.append((pos_id, ExitReason.TARGET_HIT, position.target_price))
            else:
                # Short positions (trailing not yet implemented for shorts)
                if high >= effective_stop:
                    to_close.append((pos_id, ExitReason.STOP_HIT, effective_stop))
                    continue
                if position.target_price and low <= position.target_price:
                    to_close.append((pos_id, ExitReason.TARGET_HIT, position.target_price))

        # Apply stop updates first (before closes, in case same position appears in both)
        closed_ids = {pos_id for pos_id, _, _ in to_close}
        for pos_id, new_stop in to_update:
            if pos_id not in closed_ids and pos_id in portfolio.open_positions:
                old = portfolio.open_positions[pos_id]
                portfolio.open_positions[pos_id] = replace(old, current_stop=new_stop)

        # Process exits
        for pos_id, exit_reason, exit_price in to_close:
            self._close_position(portfolio, pos_id, current_date, exit_price, exit_reason)

    def _fill_pending_orders(
        self,
        portfolio: PortfolioState,
        data_by_date: dict[str, dict[date, dict]],
        fill_date: date,
    ) -> None:
        """Fill pending orders from previous day."""
        for order in portfolio.pending_orders:
            symbol = order.signal.symbol
            symbol_data = data_by_date.get(symbol, {})
            bar = symbol_data.get(fill_date)
            if bar is None:
                continue

            # Skip if we already have a position (from another order this cycle)
            if symbol in portfolio.open_positions:
                continue

            fill = self._simulator.simulate_fill(order, bar, fill_date)
            if fill.filled:
                self._open_position(portfolio, order, fill)

        portfolio.pending_orders.clear()

    def _open_position(
        self, portfolio: PortfolioState, order: Order, fill: FillResult
    ) -> None:
        """Open a new position from a filled order."""
        position = Position(
            position_id=str(uuid.uuid4())[:8],
            strategy=order.signal.strategy,
            symbol=order.signal.symbol,
            direction=order.signal.direction,
            entry_date=fill.fill_date,
            entry_price=fill.fill_price,
            shares=order.shares,
            stop_price=order.signal.stop_price,
            target_price=order.signal.target_price,
            risk_amount=order.risk_amount,
            status=PositionStatus.OPEN,
            current_stop=order.signal.stop_price,
            metadata=dict(order.signal.metadata),
        )
        portfolio.open_positions[position.position_id] = position
        portfolio.cash -= order.shares * fill.fill_price + fill.commission

        # Update risk engine
        self._risk_engine.update_positions(list(portfolio.open_positions.values()))

    def _close_position(
        self,
        portfolio: PortfolioState,
        position_id: str,
        exit_date: date,
        exit_price: float,
        exit_reason: ExitReason,
    ) -> None:
        """Close a position and record the trade."""
        position = portfolio.open_positions.pop(position_id)

        if position.direction == Direction.LONG:
            pnl = (exit_price - position.entry_price) * position.shares
        else:
            pnl = (position.entry_price - exit_price) * position.shares

        risk_per_share = abs(position.entry_price - position.stop_price)
        r_multiple = (
            pnl / (risk_per_share * position.shares) if risk_per_share > 0 else 0.0
        )

        holding_days = (exit_date - position.entry_date).days

        trade = Trade(
            trade_id=str(uuid.uuid4())[:8],
            position=position,
            exit_date=exit_date,
            exit_price=exit_price,
            exit_reason=exit_reason,
            pnl=round(pnl, 2),
            r_multiple=round(r_multiple, 4),
            holding_days=holding_days,
        )

        portfolio.closed_trades.append(trade)
        portfolio.cash += position.shares * exit_price

        # Update risk engine and wash sale tracker
        self._risk_engine.record_trade(trade)
        self._risk_engine.update_positions(list(portfolio.open_positions.values()))
        if self._wash_sale_tracker is not None:
            self._wash_sale_tracker.on_trade_closed(trade)

    def _calculate_position_value(
        self,
        positions: dict[str, Position],
        data_by_date: dict[str, dict[date, dict]],
        current_date: date,
    ) -> float:
        """Calculate total market value of open positions."""
        total = 0.0
        for position in positions.values():
            symbol_data = data_by_date.get(position.symbol, {})
            bar = symbol_data.get(current_date)
            if bar is not None:
                close = float(bar["close"])
                if position.direction == Direction.LONG:
                    total += position.shares * close
                else:
                    # Short: value = entry_value + (entry_price - current_price) * shares
                    total += position.shares * (
                        2 * position.entry_price - close
                    )
            else:
                # Use entry price if no bar available
                total += position.shares * position.entry_price
        return total

    def _compute_atr(
        self,
        symbol_data: dict[date, dict],
        as_of_date: date,
        period: int = 14,
    ) -> float:
        """Compute Average True Range from recent bars up to as_of_date."""
        dates = sorted(d for d in symbol_data if d <= as_of_date)
        if len(dates) < 2:
            return 0.0
        recent = dates[-(period + 1):]
        true_ranges = []
        for i in range(1, len(recent)):
            curr = symbol_data[recent[i]]
            prev = symbol_data[recent[i - 1]]
            h, l, pc = float(curr["high"]), float(curr["low"]), float(prev["close"])
            true_ranges.append(max(h - l, abs(h - pc), abs(l - pc)))
        return float(np.mean(true_ranges)) if true_ranges else 0.0

    def _get_data_slice(
        self,
        data_sorted: dict[str, pd.DataFrame],
        data_date_lists: dict[str, list],
        as_of_date: date,
    ) -> dict[str, pd.DataFrame]:
        """Get data up to and including as_of_date for each symbol.

        Uses pre-sorted DataFrames and bisect for O(log n) lookups instead of
        O(n) boolean masking with repeated pd.to_datetime() conversions.
        """
        result: dict[str, pd.DataFrame] = {}
        for symbol, df in data_sorted.items():
            idx = bisect.bisect_right(data_date_lists[symbol], as_of_date)
            if idx > 0:
                result[symbol] = df.iloc[:idx]
        return result

    def _build_result(self, portfolio: PortfolioState) -> BacktestResult:
        """Build the final backtest result."""
        equity_df = pd.DataFrame(portfolio.equity_curve)
        calculator = MetricsCalculator(self._initial_equity)
        metrics = calculator.calculate(portfolio.closed_trades, equity_df)

        return BacktestResult(
            trades=portfolio.closed_trades,
            equity_curve=equity_df,
            metrics=metrics,
            initial_equity=self._initial_equity,
            final_equity=portfolio.equity,
        )


@dataclass
class BacktestResult:
    """Complete results from a backtest run."""

    trades: list[Trade]
    equity_curve: pd.DataFrame
    metrics: PerformanceMetrics
    initial_equity: float
    final_equity: float

    def trades_to_dataframe(self) -> pd.DataFrame:
        """Convert trades to a DataFrame for analysis."""
        if not self.trades:
            return pd.DataFrame()

        records = []
        for t in self.trades:
            records.append({
                "trade_id": t.trade_id,
                "strategy": t.position.strategy,
                "symbol": t.position.symbol,
                "direction": t.position.direction.value,
                "entry_date": t.position.entry_date,
                "entry_price": t.position.entry_price,
                "stop_price": t.position.stop_price,
                "target_price": t.position.target_price,
                "exit_date": t.exit_date,
                "exit_price": t.exit_price,
                "shares": t.position.shares,
                "pnl": t.pnl,
                "r_multiple": t.r_multiple,
                "exit_reason": t.exit_reason.value,
                "holding_days": t.holding_days,
            })
        return pd.DataFrame(records)
