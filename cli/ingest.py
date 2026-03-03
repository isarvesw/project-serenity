#!/usr/bin/env python3
"""Ingest historical market data into local storage.

This script fetches historical daily bars from yfinance and stores them
in the local SQLite + Parquet data store after quality checks.

Usage:
    # Ingest the full liquid S&P 500 universe (recommended)
    python cli/ingest.py --universe liquid_sp500

    # Ingest specific symbols
    python cli/ingest.py --symbols MSFT GOOGL NVDA

    # Custom date range
    python cli/ingest.py --universe liquid_sp500 --start 2020-01-01 --end 2024-12-31

    # Force re-download (overwrite existing)
    python cli/ingest.py --universe liquid_sp500 --force
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from serenity.config.loader import load_config
from serenity.domain.universe.builder import get_base_list, load_universe_config
from serenity.platform import DataCleaner, DataService, DataStore, YFinanceProvider

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_START = date(2020, 1, 1)
DEFAULT_END = date.today()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest historical market data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--symbols",
        nargs="+",
        help="Explicit list of symbols to ingest",
    )
    group.add_argument(
        "--universe",
        help="Universe config name to ingest (e.g. liquid_sp500). "
             "Pulls the base symbol list and applies restricted list.",
    )

    parser.add_argument(
        "--start",
        type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(),
        default=DEFAULT_START,
        help="Start date (YYYY-MM-DD, default: 2020-01-01)",
    )
    parser.add_argument(
        "--end",
        type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(),
        default=DEFAULT_END,
        help="End date (YYYY-MM-DD, default: today)",
    )
    parser.add_argument(
        "--config-dir",
        default="config",
        help="Path to config directory (default: config)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if data already exists",
    )
    parser.add_argument(
        "--rate-limit",
        type=float,
        default=1.0,
        help="Seconds between requests (default: 1.0)",
    )

    return parser.parse_args()


def resolve_symbols(args: argparse.Namespace, config_dir: Path) -> list[str]:
    """Resolve the list of symbols to ingest."""
    if args.symbols:
        return args.symbols

    if args.universe:
        universe_config = load_universe_config(args.universe, str(config_dir))
        symbols = get_base_list(universe_config.source.base_list)

        # Apply universe denylist
        if universe_config.denylist:
            denied = set(universe_config.denylist)
            symbols = [s for s in symbols if s not in denied]
            logger.info(f"After universe denylist: {len(symbols)} symbols")

        return symbols

    logger.error("Specify either --symbols or --universe. Example: --universe liquid_sp500")
    sys.exit(1)


def main() -> int:
    args = parse_args()
    config_dir = Path(args.config_dir)

    # Load config for paths and restricted symbols
    config = load_config(config_dir)
    project_root = Path(__file__).parent.parent
    paths = config.settings.paths.resolve(project_root)
    restricted = set(config.restricted.symbols)

    # Resolve symbol list
    symbols = resolve_symbols(args, config_dir)

    # Apply system-wide restricted symbols
    if restricted:
        removed = [s for s in symbols if s in restricted]
        if removed:
            logger.warning(f"Skipping restricted symbols: {removed}")
        symbols = [s for s in symbols if s not in restricted]

    if not symbols:
        logger.error("No symbols to ingest after applying restrictions.")
        return 1

    logger.info("=" * 60)
    logger.info("SERENITY DATA INGESTION")
    logger.info("=" * 60)
    logger.info(f"Symbols: {len(symbols)}")
    logger.info(f"Date range: {args.start} to {args.end}")
    logger.info(f"Storage: {paths.clean_dir}")
    logger.info("")

    # Initialize data pipeline
    provider = YFinanceProvider(
        rate_limit_seconds=args.rate_limit,
        max_retries=3,
        timeout_seconds=30,
    )
    store = DataStore(clean_dir=paths.clean_dir, db_path=paths.db_path)
    cleaner = DataCleaner()
    service = DataService(provider, store, cleaner)

    # Ingest
    success_count = 0
    failed: list[str] = []

    for i, symbol in enumerate(symbols, 1):
        logger.info(f"[{i}/{len(symbols)}] {symbol}")

        if not args.force and store.has_symbol(symbol):
            meta = store.get_metadata(symbol)
            logger.info(f"  already have {meta['bar_count']} bars "
                        f"({meta['first_date']} to {meta['last_date']}) — skipping")
            success_count += 1
            continue

        try:
            ok = service.ingest(symbol, args.start, args.end)
            if ok:
                meta = store.get_metadata(symbol)
                logger.info(f"  ✓ {meta['bar_count']} bars ingested")
                success_count += 1
            else:
                logger.warning(f"  ✗ no data returned")
                failed.append(symbol)
        except Exception as e:
            logger.error(f"  ✗ {e}")
            failed.append(symbol)

    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Done: {success_count}/{len(symbols)} succeeded")
    if failed:
        logger.warning(f"Failed ({len(failed)}): {', '.join(failed)}")

    available = service.available_symbols()
    logger.info(f"Total symbols in storage: {len(available)}")

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
