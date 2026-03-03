#!/usr/bin/env python3
"""Fetch VIX (CBOE Volatility Index) data and save to local storage.

Stores VIX as VIX.parquet in the same clean data directory used by the
backtest engine, so it can be loaded alongside equity data for volatility
adjustment in the risk engine.

Usage:
    python cli/fetch_vix.py
    python cli/fetch_vix.py --start 2018-01-01 --config-dir config
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pandas as pd
import yfinance as yf

from serenity.config.loader import load_config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

VIX_TICKER = "^VIX"
VIX_SYMBOL = "VIX"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch VIX data")
    parser.add_argument("--config-dir", default="config")
    parser.add_argument(
        "--start",
        default="2018-01-01",
        help="Start date (YYYY-MM-DD). Default: 2018-01-01 for adequate percentile history.",
    )
    parser.add_argument("--end", default=str(date.today()))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config_dir = Path(args.config_dir)

    config = load_config(config_dir)
    project_root = Path(__file__).parent.parent
    paths = config.settings.paths.resolve(project_root)
    clean_dir = Path(paths.clean_dir)
    clean_dir.mkdir(parents=True, exist_ok=True)

    output_path = clean_dir / f"{VIX_SYMBOL}.parquet"

    logger.info(f"Fetching {VIX_TICKER} from {args.start} to {args.end}...")

    end_str = (date.fromisoformat(args.end) + timedelta(days=1)).isoformat()
    raw = yf.download(VIX_TICKER, start=args.start, end=end_str, progress=False, auto_adjust=True)

    if raw.empty:
        logger.error("No data returned from yfinance")
        return 1

    # Flatten MultiIndex columns if present
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = [col[0].lower() for col in raw.columns]
    else:
        raw.columns = [c.lower() for c in raw.columns]

    raw = raw.reset_index()
    raw = raw.rename(columns={"Date": "date", "Open": "open", "High": "high",
                               "Low": "low", "Close": "close", "Volume": "volume"})

    # Ensure date column is date type
    raw["date"] = pd.to_datetime(raw["date"]).dt.date

    # Keep only needed columns (VIX has no volume worth keeping)
    cols = [c for c in ["date", "open", "high", "low", "close"] if c in raw.columns]
    df = raw[cols].dropna(subset=["close"])

    df.to_parquet(output_path, index=False)
    logger.info(f"Saved {len(df)} bars to {output_path}")
    logger.info(f"VIX range: {df['close'].min():.1f} – {df['close'].max():.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
