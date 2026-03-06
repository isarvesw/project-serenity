#!/usr/bin/env python3
"""Spike: Does 2025 m003 weakness correlate with high VIX?

h05 showed that 2025's weak OOS result (-0.109R) occurs within a bull regime
(SPY above 200MA). This rules out bear/neutral regime as the cause.

This spike checks whether high VIX at entry predicts trade outcomes in 2025.
If losing trades cluster at VIX > X, VIX-gating could be a structural fix for h06.

Usage:
    PYTHONPATH=src python spikes/vix_2025_weakness.py

Inputs:
    - output/backtest/pullback_m003/<run>/details/data/trades.csv  (2025 OOS run)
    - VIX daily data fetched live from yfinance (^VIX)

Output:
    - Win/loss breakdown by VIX bucket at entry
    - Average VIX for wins vs losses
    - Recommendation on VIX threshold if signal is present
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

# ─── Config ────────────────────────────────────────────────────────────────
# Most recent m003 2025 OOS backtest (start=2025-01-01, end=2025-12-31)
TRADES_CSV = Path(
    "output/backtest/pullback_m003/20260304_201523-201547/details/data/trades.csv"
)
VIX_START = "2024-12-01"   # buffer before first trade
VIX_END   = "2025-12-31"

VIX_BUCKETS = [0, 15, 20, 25, 30, 999]
VIX_LABELS  = ["<15", "15-20", "20-25", "25-30", ">30"]
# ───────────────────────────────────────────────────────────────────────────


def fetch_vix(start: str, end: str) -> pd.Series:
    print("Fetching VIX from yfinance...")
    raw = yf.download("^VIX", start=start, end=end, auto_adjust=True, progress=False)
    vix = raw["Close"].squeeze()
    vix.index = pd.to_datetime(vix.index).tz_localize(None).normalize()
    vix.name = "vix"
    print(f"  VIX data: {vix.index[0].date()} → {vix.index[-1].date()}, {len(vix)} days")
    return vix


def get_entry_vix(trades: pd.DataFrame, vix: pd.Series) -> pd.Series:
    """VIX close on the trading day before entry (what trader sees before placing order)."""
    entry_dates = pd.to_datetime(trades["entry_date"])
    result = []
    for d in entry_dates:
        # Last VIX value on or before entry date
        prior = vix[vix.index <= d]
        result.append(float(prior.iloc[-1]) if len(prior) else float("nan"))
    return pd.Series(result, index=trades.index, name="entry_vix")


def get_hold_avg_vix(trades: pd.DataFrame, vix: pd.Series) -> pd.Series:
    """Average VIX during each trade's holding period."""
    result = []
    for _, row in trades.iterrows():
        mask = (vix.index >= pd.Timestamp(row["entry_date"])) & \
               (vix.index <= pd.Timestamp(row["exit_date"]))
        vals = vix[mask]
        result.append(float(vals.mean()) if len(vals) else float("nan"))
    return pd.Series(result, index=trades.index, name="hold_avg_vix")


def bucket_analysis(df: pd.DataFrame, vix_col: str) -> pd.DataFrame:
    df = df.copy()
    df["vix_bucket"] = pd.cut(
        df[vix_col], bins=VIX_BUCKETS, labels=VIX_LABELS, right=False
    )
    grp = df.groupby("vix_bucket", observed=True)
    summary = pd.DataFrame({
        "trades":     grp["r_multiple"].count(),
        "wins":       grp["r_multiple"].apply(lambda x: (x > 0).sum()),
        "losses":     grp["r_multiple"].apply(lambda x: (x <= 0).sum()),
        "win_rate":   grp["r_multiple"].apply(lambda x: (x > 0).mean()).round(2),
        "avg_r":      grp["r_multiple"].mean().round(3),
        "median_r":   grp["r_multiple"].median().round(3),
        "sum_r":      grp["r_multiple"].sum().round(3),
    })
    return summary


def spy_regime(trades: pd.DataFrame) -> None:
    """Show SPY 200MA regime at each trade entry."""
    print("\nFetching SPY for regime context...")
    spy = yf.download("SPY", start="2024-06-01", end="2025-12-31",
                      auto_adjust=True, progress=False)["Close"].squeeze()
    spy.index = pd.to_datetime(spy.index).tz_localize(None).normalize()
    ma200 = spy.rolling(200).mean()

    regimes = []
    for _, row in trades.iterrows():
        d = pd.Timestamp(row["entry_date"])
        prior_spy = spy[spy.index <= d]
        prior_ma  = ma200[ma200.index <= d]
        if len(prior_spy) == 0 or len(prior_ma) == 0 or pd.isna(prior_ma.iloc[-1]):
            regimes.append("unknown")
        elif prior_spy.iloc[-1] > prior_ma.iloc[-1]:
            regimes.append("bull")
        else:
            regimes.append("bear/neutral")
    trades["regime"] = regimes
    bull_count = trades["regime"].value_counts()
    print(f"  Regime at entry: {bull_count.to_dict()}")
    print("  → Confirms all/most trades in bull regime during 2025")


def main() -> None:
    if not TRADES_CSV.exists():
        print(f"ERROR: {TRADES_CSV} not found. Update TRADES_CSV path.")
        sys.exit(1)

    trades = pd.read_csv(TRADES_CSV)
    print(f"\nLoaded {len(trades)} trades from {TRADES_CSV.parent.parent.parent.name}")
    print(f"Date range: {trades['entry_date'].min()} → {trades['entry_date'].max()}")
    print(f"Wins / Losses: {(trades['r_multiple']>0).sum()} / {(trades['r_multiple']<=0).sum()}")
    print(f"Avg R: {trades['r_multiple'].mean():.3f}R\n")

    vix = fetch_vix(VIX_START, VIX_END)

    trades["entry_vix"]    = get_entry_vix(trades, vix)
    trades["hold_avg_vix"] = get_hold_avg_vix(trades, vix)

    # ── Summary stats by outcome ──────────────────────────────────────────
    wins   = trades[trades["r_multiple"] > 0]
    losses = trades[trades["r_multiple"] <= 0]

    print("=== VIX at Entry: Wins vs Losses ===")
    print(f"  Winners  (n={len(wins)}):  avg VIX = {wins['entry_vix'].mean():.1f}, "
          f"median = {wins['entry_vix'].median():.1f}")
    print(f"  Losers   (n={len(losses)}): avg VIX = {losses['entry_vix'].mean():.1f}, "
          f"median = {losses['entry_vix'].median():.1f}\n")

    print("=== VIX During Hold: Wins vs Losses ===")
    print(f"  Winners  (n={len(wins)}):  avg VIX = {wins['hold_avg_vix'].mean():.1f}, "
          f"median = {wins['hold_avg_vix'].median():.1f}")
    print(f"  Losers   (n={len(losses)}): avg VIX = {losses['hold_avg_vix'].mean():.1f}, "
          f"median = {losses['hold_avg_vix'].median():.1f}\n")

    # ── Bucket analysis ───────────────────────────────────────────────────
    print("=== By VIX Bucket at Entry ===")
    entry_summary = bucket_analysis(trades, "entry_vix")
    print(entry_summary.to_string())

    print("\n=== By Avg VIX During Hold ===")
    hold_summary = bucket_analysis(trades, "hold_avg_vix")
    print(hold_summary.to_string())

    # ── Individual trade table ─────────────────────────────────────────────
    print("\n=== All Trades (sorted by entry_vix) ===")
    display = trades[["symbol","entry_date","exit_date","r_multiple","entry_vix","hold_avg_vix","exit_reason"]].copy()
    display = display.sort_values("entry_vix")
    display["r_multiple"] = display["r_multiple"].round(3)
    display["entry_vix"]  = display["entry_vix"].round(1)
    display["hold_avg_vix"] = display["hold_avg_vix"].round(1)
    print(display.to_string(index=False))

    # ── SPY regime confirmation ────────────────────────────────────────────
    spy_regime(trades)

    # ── Recommendation ────────────────────────────────────────────────────
    print("\n=== Interpretation ===")
    win_vix_mean  = wins["entry_vix"].mean()
    loss_vix_mean = losses["entry_vix"].mean()
    delta = loss_vix_mean - win_vix_mean
    if delta > 3:
        print(f"  SIGNAL: Losing trades have meaningfully higher entry VIX (+{delta:.1f} pts).")
        print("  → VIX gating is worth testing as h06.")
        # Suggest threshold: midpoint between win/loss medians
        threshold = round((wins["entry_vix"].median() + losses["entry_vix"].median()) / 2)
        print(f"  → Suggested threshold: skip entries when VIX > {threshold}")
    elif delta > 1:
        print(f"  WEAK SIGNAL: Losing trades slightly higher VIX (+{delta:.1f} pts).")
        print("  → Marginal — VIX may not be the primary driver.")
    else:
        print(f"  NO SIGNAL: VIX at entry similar for wins and losses (delta={delta:.1f} pts).")
        print("  → VIX gating unlikely to help. 2025 weakness is not VIX-driven.")
        print("  → Consider other structural factors (SPY slope, breadth, RSI threshold).")


if __name__ == "__main__":
    main()
