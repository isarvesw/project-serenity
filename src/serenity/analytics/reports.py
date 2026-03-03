"""Text/CLI performance reports."""

from __future__ import annotations

from serenity.execution import BacktestResult
from serenity.execution import PerformanceMetrics


def _holding_style(avg_days: float) -> str:
    """Classify avg holding period into a trading style label."""
    if avg_days < 5:
        return "scalp (<5d)"
    if avg_days < 30:
        return "swing (5-30d)"
    if avg_days < 90:
        return "positional (30-90d)"
    return "trend-following (90d+)"


def format_metrics_report(result: BacktestResult) -> str:
    """Generate a formatted text report from backtest results."""
    m = result.metrics
    lines = [
        "=" * 60,
        "SERENITY BACKTEST REPORT",
        "=" * 60,
        "",
        "--- Portfolio Summary ---",
        f"  Initial Equity:      ${result.initial_equity:>12,.2f}",
        f"  Final Equity:        ${result.final_equity:>12,.2f}",
        f"  Total Return:        {m.total_return_pct:>12.2f}%",
        f"  Annualized Return:   {m.annualized_return_pct:>12.2f}%",
        f"  Sharpe Ratio:        {m.sharpe_ratio:>12.2f}",
        f"  Max Drawdown:        {m.max_drawdown_pct:>12.2f}%",
        f"  Peak Equity:         ${m.peak_equity:>12,.2f}",
        "",
        "--- Trade Statistics ---",
        f"  Total Trades:        {m.total_trades:>12d}",
        f"  Win Rate:            {m.win_rate * 100:>12.1f}%",
        f"  Winners:             {m.winning_trades:>12d}",
        f"  Losers:              {m.losing_trades:>12d}",
        "",
        "--- PnL ---",
        f"  Total PnL:           ${m.total_pnl:>12,.2f}",
        f"  Avg Winner:          ${m.avg_winner:>12,.2f}",
        f"  Avg Loser:           ${m.avg_loser:>12,.2f}",
        f"  Largest Winner:      ${m.largest_winner:>12,.2f}",
        f"  Largest Loser:       ${m.largest_loser:>12,.2f}",
        "",
        "--- R-Multiples ---",
        f"  Expectancy:          {m.expectancy_r:>12.4f}R",
        f"  Profit Factor:       {m.profit_factor:>12.2f}",
        "",
        "--- Holding Period ---",
        f"  Avg Holding Days:    {m.avg_holding_days:>12.1f}",
        f"  Min Holding Days:    {m.min_holding_days:>12d}",
        f"  Max Holding Days:    {m.max_holding_days:>12d}",
        f"  Style:               {_holding_style(m.avg_holding_days):>12}",
        "",
        "--- Duration Breakdown ---",
        f"  Day trades (≤1d):    {m.pct_day_trades:>11.1f}%"
        + ("  ⚠ compliance flag" if m.pct_day_trades > 0 else ""),
        f"  Swing (2-29d):       {m.pct_swing_trades:>11.1f}%",
        f"  Positional (30-89d): {m.pct_positional_trades:>11.1f}%",
        f"  Trend (90d+):        {m.pct_trend_trades:>11.1f}%",
    ]

    # Strategy breakdown
    if m.strategy_metrics:
        lines.append("")
        lines.append("--- Strategy Breakdown ---")
        for strat, sm in sorted(m.strategy_metrics.items()):
            lines.append(f"  {strat}:")
            lines.append(f"    Trades: {sm['trade_count']}, "
                         f"Win Rate: {sm['win_rate'] * 100:.1f}%, "
                         f"Expectancy: {sm['expectancy_r']:.4f}R, "
                         f"PF: {sm['profit_factor']:.2f}, "
                         f"PnL: ${sm['total_pnl']:,.2f}")

    lines.append("")
    lines.append("=" * 60)
    return "\n".join(lines)
