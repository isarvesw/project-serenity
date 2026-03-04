"""Chart visualizations for backtest results."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

from serenity.execution import BacktestResult


def plot_backtest_results(
    result: BacktestResult,
    save_dir: str | Path,
    show: bool = False,
    spy_df: pd.DataFrame | None = None,
    pdf_path: str | Path | None = None,
) -> None:
    """Generate and save all standard backtest charts.

    Saves three PNG charts to save_dir and a combined PDF to pdf_path.

    Args:
        result: BacktestResult from a backtest run.
        save_dir: Directory to save chart PNG images (details/charts/).
        show: If True, display charts interactively (default: False).
        spy_df: Optional SPY OHLCV DataFrame for buy-and-hold baseline.
        pdf_path: Path for the combined PDF report. Defaults to
            save_dir/summary.pdf if not provided.
    """
    save_path = Path(save_dir)
    save_path.mkdir(parents=True, exist_ok=True)

    # Generate each PNG chart
    plot_equity_curve(result, save_path / "equity_curve.png", show=show, spy_df=spy_df)
    plot_drawdown(result, save_path / "drawdown.png", show=show)
    plot_r_distribution(result, save_path / "r_distribution.png", show=show)

    # Combined PDF — caller can redirect to run root (summary.pdf)
    resolved_pdf_path = Path(pdf_path) if pdf_path else save_path / "summary.pdf"
    plot_pdf_report(result, resolved_pdf_path, spy_df=spy_df)


def plot_pdf_report(
    result: BacktestResult,
    save_path: str | Path,
    spy_df: pd.DataFrame | None = None,
) -> None:
    """Combine all standard charts into a single PDF report.

    Saves equity curve, drawdown, and R-distribution as consecutive pages.

    Args:
        result: BacktestResult from a backtest run.
        save_path: Path to write the PDF file.
        spy_df: Optional SPY OHLCV DataFrame for buy-and-hold baseline.
    """
    save_path = Path(save_path)
    with PdfPages(save_path) as pdf:
        # Page 1: equity curve
        _make_equity_curve_fig(result, spy_df=spy_df)
        pdf.savefig(bbox_inches="tight")
        plt.close()

        # Page 2: drawdown
        _make_drawdown_fig(result)
        pdf.savefig(bbox_inches="tight")
        plt.close()

        # Page 3: R-distribution
        if result.trades:
            _make_r_distribution_fig(result)
            pdf.savefig(bbox_inches="tight")
            plt.close()


def plot_equity_curve(
    result: BacktestResult,
    save_path: str | Path,
    show: bool = False,
    spy_df: pd.DataFrame | None = None,
) -> None:
    """Plot equity curve over time and save to file."""
    if result.equity_curve.empty:
        print("No equity curve data to plot")
        return
    _make_equity_curve_fig(result, spy_df=spy_df)
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close()


def plot_drawdown(
    result: BacktestResult,
    save_path: str | Path,
    show: bool = False,
) -> None:
    """Plot drawdown percentage over time and save to file."""
    if result.equity_curve.empty:
        print("No equity curve data to plot")
        return
    _make_drawdown_fig(result)
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close()


def plot_r_distribution(
    result: BacktestResult,
    save_path: str | Path,
    show: bool = False,
) -> None:
    """Plot histogram of R-multiples from all trades and save to file."""
    if not result.trades:
        print("No trades to plot")
        return
    _make_r_distribution_fig(result)
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close()


# ---------------------------------------------------------------------------
# Private figure builders (shared by PNG and PDF code paths)
# ---------------------------------------------------------------------------

def _make_equity_curve_fig(
    result: BacktestResult,
    spy_df: pd.DataFrame | None = None,
) -> None:
    equity_curve = result.equity_curve
    fig, ax = plt.subplots(figsize=(12, 6))

    dates = pd.to_datetime(equity_curve["date"])
    equity = equity_curve["equity"]

    ax.plot(dates, equity, linewidth=2, color="#2E86AB", label="Strategy")
    ax.axhline(
        y=result.initial_equity,
        color="#A23B72",
        linestyle="--",
        linewidth=1,
        alpha=0.7,
        label=f"Initial: ${result.initial_equity:,.0f}",
    )

    # SPY buy-and-hold baseline: normalized to start at initial_equity
    if spy_df is not None and not spy_df.empty:
        spy = spy_df.copy()
        spy["date"] = pd.to_datetime(spy["date"])
        start_date = dates.iloc[0]
        end_date = dates.iloc[-1]
        spy = spy[(spy["date"] >= start_date) & (spy["date"] <= end_date)].sort_values("date")
        if not spy.empty:
            spy_base = float(spy["close"].iloc[0])
            spy_normalized = spy["close"] / spy_base * result.initial_equity
            spy_final = float(spy_normalized.iloc[-1])
            spy_return = (spy_final / result.initial_equity - 1) * 100
            ax.plot(
                spy["date"], spy_normalized,
                linewidth=1.5, color="#9E9E9E", linestyle="--", alpha=0.8,
                label=f"S&P 500 ({spy_return:+.1f}%)",
            )

    ax.set_xlabel("Date", fontsize=12)
    ax.set_ylabel("Equity ($)", fontsize=12)
    ax.set_title("Portfolio Equity Curve vs S&P 500", fontsize=14, fontweight="bold")
    ax.grid(True, alpha=0.3, linestyle=":")
    ax.legend(loc="best", fontsize=10)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"${x:,.0f}"))

    metrics = result.metrics
    annotation = (
        f"Final: ${result.final_equity:,.0f}\n"
        f"Return: {metrics.total_return_pct:.1f}%\n"
        f"Max DD: {metrics.max_drawdown_pct:.1f}%\n"
        f"Sharpe: {metrics.sharpe_ratio:.2f}"
    )
    ax.text(
        0.02, 0.98, annotation, transform=ax.transAxes,
        fontsize=10, verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5),
    )
    plt.tight_layout()


def _make_drawdown_fig(result: BacktestResult) -> None:
    equity_curve = result.equity_curve
    equity = equity_curve["equity"].values
    running_max = np.maximum.accumulate(equity)
    drawdown_pct = ((equity - running_max) / running_max) * 100

    fig, ax = plt.subplots(figsize=(12, 6))
    dates = pd.to_datetime(equity_curve["date"])

    ax.fill_between(dates, drawdown_pct, 0, color="#D90429", alpha=0.5, label="Drawdown")
    ax.plot(dates, drawdown_pct, linewidth=1.5, color="#8B0000")

    ax.set_xlabel("Date", fontsize=12)
    ax.set_ylabel("Drawdown (%)", fontsize=12)
    ax.set_title("Drawdown Over Time", fontsize=14, fontweight="bold")
    ax.grid(True, alpha=0.3, linestyle=":")
    ax.legend(loc="lower right", fontsize=10)

    max_dd = result.metrics.max_drawdown_pct
    ax.text(
        0.02, 0.02, f"Max Drawdown: {max_dd:.2f}%", transform=ax.transAxes,
        fontsize=11, verticalalignment="bottom",
        bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5),
    )
    plt.tight_layout()


def _make_r_distribution_fig(result: BacktestResult) -> None:
    r_multiples = [t.r_multiple for t in result.trades]

    fig, ax = plt.subplots(figsize=(10, 6))
    n, bins, patches = ax.hist(
        r_multiples, bins=30, color="#06A77D", alpha=0.7,
        edgecolor="black", linewidth=0.5,
    )

    for i, patch in enumerate(patches):
        patch.set_facecolor("#D90429" if bins[i] < 0 else "#06A77D")

    ax.axvline(x=0, color="black", linestyle="--", linewidth=1.5, alpha=0.7)

    expectancy = result.metrics.expectancy_r
    ax.axvline(
        x=expectancy, color="#FF6B35", linestyle="-", linewidth=2,
        label=f"Expectancy: {expectancy:.3f}R",
    )

    ax.set_xlabel("R-Multiple", fontsize=12)
    ax.set_ylabel("Frequency", fontsize=12)
    ax.set_title("R-Multiple Distribution", fontsize=14, fontweight="bold")
    ax.grid(True, alpha=0.3, linestyle=":", axis="y")
    ax.legend(loc="best", fontsize=10)

    metrics = result.metrics
    annotation = (
        f"Trades: {metrics.total_trades}\n"
        f"Win Rate: {metrics.win_rate * 100:.1f}%\n"
        f"Expectancy: {metrics.expectancy_r:.3f}R\n"
        f"Profit Factor: {metrics.profit_factor:.2f}"
    )
    ax.text(
        0.98, 0.98, annotation, transform=ax.transAxes,
        fontsize=10, verticalalignment="top", horizontalalignment="right",
        bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5),
    )
    plt.tight_layout()
