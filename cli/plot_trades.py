#!/usr/bin/env python3
"""Plot per-trade candlestick charts with entry, exit, and stop annotations.

Reads trades.csv produced by cli/backtest.py, looks up OHLCV data for each
trade's symbol, and renders a candlestick chart showing the trade context.

Usage:
    # Top 20 trades by absolute R-multiple (default)
    python cli/plot_trades.py

    # All trades
    python cli/plot_trades.py --all

    # Top 10, with 100-day MA overlay
    python cli/plot_trades.py --top 10 --show-ma

    # Custom results / data directory
    python cli/plot_trades.py --results output/backtest --data-dir data/market/daily --top 20
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Chart styling
BULL_COLOR = "#26a69a"   # green candle body
BEAR_COLOR = "#ef5350"   # red candle body
WICK_COLOR = "#555555"
ENTRY_COLOR = "#1565c0"  # blue
EXIT_WIN_COLOR = "#2e7d32"   # dark green
EXIT_LOSS_COLOR = "#c62828"  # dark red
EXIT_TRAIL_COLOR = "#e65100" # orange
STOP_COLOR = "#c62828"
TARGET_COLOR = "#2e7d32"
MA_COLOR = "#9c27b0"         # purple


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot per-trade candlestick charts",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--results", default="output/backtest",
                        help="Base, strategy, or specific run directory. Auto-resolves to "
                             "the latest run with a trades.csv. "
                             "Structure: output/backtest/<strategy>/YYYYMMDD_HHMMSS-HHMMSS/")
    parser.add_argument("--data-dir", default="data/market/daily",
                        help="Directory with per-symbol parquet files")
    parser.add_argument("--output", default=None,
                        help="Output directory for charts (default: <results>/trades/)")

    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--top", type=int, default=20, metavar="N",
                       help="Plot top N trades by |R-multiple| (default: 20)")
    scope.add_argument("--all", action="store_true",
                       help="Plot every trade (can be many files)")

    parser.add_argument("--show-ma", action="store_true",
                        help="Overlay the 100-day MA on each chart")
    parser.add_argument("--context-bars", type=int, default=20,
                        help="Bars of context to show before entry (default: 20)")
    parser.add_argument("--show", action="store_true",
                        help="Display charts interactively (in addition to saving)")
    return parser.parse_args()


def resolve_results_dir(results_arg: Path) -> Path:
    """Resolve to the most recent *completed* run sub-directory.

    Accepts three forms:
    - Specific run dir:   output/backtest/pullback_minimal/20260303_014200-014537/  → used directly
    - Strategy dir:       output/backtest/pullback_minimal/                          → latest run inside
    - Base dir:           output/backtest/                                           → latest run across all strategies

    Run directory naming (produced by cli/backtest.py):
      YYYYMMDD_HHMMSS           — in-progress (no summary.pdf yet)
      YYYYMMDD_HHMMSS-HHMMSS   — completed successfully
      YYYYMMDD_HHMMSS-error     — failed run (no valid results)
    """
    if (results_arg / "summary.pdf").exists():
        return results_arg  # already pointing at a specific run dir

    # Collect all run dirs (two levels deep: strategy/run or one level: run)
    candidates = []
    for child in results_arg.iterdir():
        if not child.is_dir():
            continue
        if (child / "summary.pdf").exists():
            candidates.append(child)          # one level deep
        else:
            for grandchild in child.iterdir():
                if grandchild.is_dir() and (grandchild / "summary.pdf").exists():
                    candidates.append(grandchild)   # two levels deep

    if not candidates:
        logger.error(
            f"No completed run directories found under {results_arg}. "
            "Run cli/backtest.py first."
        )
        sys.exit(1)

    # Sort by the start-timestamp prefix (first 15 chars: YYYYMMDD_HHMMSS).
    # This correctly orders both old-style names and new YYYYMMDD_HHMMSS-* names.
    latest = sorted(candidates, key=lambda d: d.name[:15], reverse=True)[0]
    logger.info(f"Using latest run: {latest.relative_to(results_arg)}")
    return latest


def load_trades(results_dir: Path) -> pd.DataFrame:
    """Load trades.csv produced by cli/backtest.py."""
    path = results_dir / "details" / "data" / "trades.csv"
    if not path.exists():
        logger.error(f"trades.csv not found at {path}.")
        sys.exit(1)
    df = pd.read_csv(path, parse_dates=["entry_date", "exit_date"])
    logger.info(f"Loaded {len(df)} trades from {path}")
    return df


def load_ohlcv(symbol: str, data_dir: Path) -> pd.DataFrame | None:
    """Load OHLCV parquet for a symbol."""
    path = data_dir / f"{symbol}.parquet"
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


def select_trades(trades: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    """Apply --all / --top N selection."""
    if args.all:
        logger.info(f"Plotting all {len(trades)} trades")
        return trades
    n = args.top
    selected = trades.reindex(trades["r_multiple"].abs().nlargest(n).index)
    logger.info(f"Plotting top {len(selected)} trades by |R-multiple|")
    return selected


def _draw_candles(ax, ohlcv: pd.DataFrame, x_idx: np.ndarray) -> None:
    """Draw candlestick bars on ax."""
    width = 0.6
    for i, (_, row) in zip(x_idx, ohlcv.iterrows()):
        is_bull = row["close"] >= row["open"]
        color = BULL_COLOR if is_bull else BEAR_COLOR
        body_lo = min(row["open"], row["close"])
        body_hi = max(row["open"], row["close"])
        # Wick
        ax.plot([i, i], [row["low"], row["high"]], color=WICK_COLOR, linewidth=0.8, zorder=2)
        # Body
        ax.bar(i, body_hi - body_lo, bottom=body_lo, width=width,
               color=color, edgecolor=color, linewidth=0.5, zorder=3)


def plot_trade(
    trade: pd.Series,
    ohlcv: pd.DataFrame,
    output_dir: Path,
    context_bars: int,
    show_ma: bool,
    show: bool,
) -> plt.Figure | None:
    """Render and save one trade chart. Returns the Figure (caller must close it)."""
    symbol = trade["symbol"]
    entry_date = pd.Timestamp(trade["entry_date"])
    exit_date = pd.Timestamp(trade["exit_date"])
    entry_price = trade["entry_price"]
    exit_price = trade["exit_price"]
    stop_price = trade["stop_price"] if "stop_price" in trade else None
    target_price = trade["target_price"] if "target_price" in trade else None
    r_multiple = trade["r_multiple"]
    exit_reason = trade.get("exit_reason", "")

    # Slice window: context_bars before entry through exit + 5 bars after
    entry_idx = ohlcv[ohlcv["date"] <= entry_date].index[-1] if not ohlcv[ohlcv["date"] <= entry_date].empty else None
    exit_idx = ohlcv[ohlcv["date"] <= exit_date].index[-1] if not ohlcv[ohlcv["date"] <= exit_date].empty else None

    if entry_idx is None or exit_idx is None:
        logger.warning(f"  No matching bars for {symbol} {entry_date.date()} — skipping")
        return None

    start_idx = max(0, entry_idx - context_bars)
    end_idx = min(len(ohlcv) - 1, exit_idx + 5)
    window = ohlcv.loc[start_idx:end_idx].reset_index(drop=True)

    if window.empty:
        return None

    x = np.arange(len(window))
    entry_x = (window["date"] - entry_date).abs().argmin()
    exit_x = (window["date"] - exit_date).abs().argmin()

    # --- Figure ---
    fig, ax = plt.subplots(figsize=(14, 7))
    _draw_candles(ax, window, x)

    # MA overlay
    if show_ma and len(ohlcv) >= 100:
        full_close = ohlcv["close"].values
        ma_full = pd.Series(full_close).rolling(100).mean().values
        ma_window = ma_full[start_idx:end_idx + 1]
        valid = ~np.isnan(ma_window)
        if valid.any():
            ax.plot(x[valid], ma_window[valid], color=MA_COLOR, linewidth=1.2,
                    linestyle="--", label="100d MA", zorder=4, alpha=0.85)

    # Stop line (dashed red, spans from entry to exit)
    if stop_price is not None:
        ax.hlines(stop_price, entry_x - 0.5, exit_x + 0.5,
                  colors=STOP_COLOR, linestyles="--", linewidth=1.2,
                  label=f"Stop ${stop_price:.2f}", zorder=5)

    # Target line (dashed green)
    if target_price is not None:
        ax.hlines(target_price, entry_x - 0.5, exit_x + 0.5,
                  colors=TARGET_COLOR, linestyles=":", linewidth=1.2,
                  label=f"Target ${target_price:.2f}", zorder=5)

    # Entry marker
    entry_low = window.loc[entry_x, "low"] * 0.998
    ax.plot(entry_x, entry_low, marker="^", color=ENTRY_COLOR,
            markersize=10, zorder=6, label=f"Entry ${entry_price:.2f}")

    # Exit marker
    if exit_reason == "trailing_stop":
        exit_color = EXIT_TRAIL_COLOR
    elif r_multiple >= 0:
        exit_color = EXIT_WIN_COLOR
    else:
        exit_color = EXIT_LOSS_COLOR

    exit_high = window.loc[exit_x, "high"] * 1.002
    ax.plot(exit_x, exit_high, marker="v", color=exit_color,
            markersize=10, zorder=6, label=f"Exit ${exit_price:.2f} ({exit_reason})")

    # Entry / exit vertical shading
    ax.axvspan(entry_x - 0.4, entry_x + 0.4, alpha=0.12, color=ENTRY_COLOR, zorder=1)
    ax.axvspan(exit_x - 0.4, exit_x + 0.4, alpha=0.12, color=exit_color, zorder=1)

    # X-axis: show date labels sparsely
    step = max(1, len(window) // 8)
    ax.set_xticks(x[::step])
    ax.set_xticklabels(
        [window.loc[i, "date"].strftime("%b %d") for i in x[::step]],
        rotation=30, ha="right", fontsize=8,
    )

    # R-multiple colour for title
    r_color = EXIT_WIN_COLOR if r_multiple >= 0 else EXIT_LOSS_COLOR
    r_sign = "+" if r_multiple >= 0 else ""
    title = (
        f"{symbol}  |  Entry {entry_date.strftime('%Y-%m-%d')} → "
        f"Exit {exit_date.strftime('%Y-%m-%d')}  |  "
        f"R = {r_sign}{r_multiple:.2f}"
    )
    ax.set_title(title, fontsize=12, fontweight="bold", color=r_color)
    ax.set_ylabel("Price ($)", fontsize=10)
    ax.grid(True, alpha=0.25, linestyle=":")
    ax.legend(loc="upper left", fontsize=8, framealpha=0.8)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:.2f}"))

    plt.tight_layout()
    fname = f"{symbol}_{entry_date.strftime('%Y%m%d')}_{r_sign.replace('+','p')}{abs(r_multiple):.2f}R.png"
    save_path = output_dir / fname
    plt.savefig(save_path, dpi=130, bbox_inches="tight")
    if show:
        plt.show()

    logger.info(f"  Saved: {save_path.name}")
    return fig


def main() -> int:
    args = parse_args()

    results_dir = resolve_results_dir(Path(args.results))
    data_dir = Path(args.data_dir)
    output_dir = Path(args.output) if args.output else results_dir / "details" / "trades"
    output_dir.mkdir(parents=True, exist_ok=True)

    trades = load_trades(results_dir)
    selected = select_trades(trades, args)

    if selected.empty:
        logger.error("No trades to plot.")
        return 1

    # Sort selected trades chronologically for PDF (selection was by |R|)
    selected_chrono = selected.sort_values("entry_date")

    ok = 0
    pdf_path = results_dir / "trades.pdf"  # root-level, alongside summary.pdf
    with PdfPages(pdf_path) as pdf:
        for _, trade in selected_chrono.iterrows():
            symbol = trade["symbol"]
            ohlcv = load_ohlcv(symbol, data_dir)
            if ohlcv is None:
                logger.warning(f"  No parquet data for {symbol} — skipping")
                continue
            fig = plot_trade(
                trade=trade,
                ohlcv=ohlcv,
                output_dir=output_dir,
                context_bars=args.context_bars,
                show_ma=args.show_ma,
                show=args.show,
            )
            if fig is not None:
                pdf.savefig(fig, bbox_inches="tight")
                plt.close(fig)
                ok += 1

    logger.info(f"  Saved: {pdf_path} ({ok} pages)")
    logger.info(f"\nDone. {ok}/{len(selected)} charts saved to {output_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
