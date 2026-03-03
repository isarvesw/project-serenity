#!/usr/bin/env python3
"""Ingest historical market data into local storage.

This script fetches historical daily bars from yfinance and stores them
in the local SQLite + Parquet data store after quality checks.

Usage:
    # Ingest default test symbols
    python scripts/ingest_data.py

    # Ingest specific symbols
    python scripts/ingest_data.py --symbols AAPL MSFT GOOGL

    # Ingest from universe config
    python scripts/ingest_data.py --universe swing_universe

    # Custom date range
    python scripts/ingest_data.py --start 2020-01-01 --end 2024-12-31

    # Force re-download (overwrite existing)
    python scripts/ingest_data.py --force
"""

import argparse
import logging
from datetime import date, datetime
from pathlib import Path

from serenity.config.loader import load_config
from serenity.platform.data.providers.yfinance_provider import YFinanceProvider
from serenity.platform.data.storage import DataStore
from serenity.platform.data.cleaning import DataCleaner
from serenity.platform.data.serving import DataService

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Default symbols for testing
DEFAULT_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "NVDA", "TSLA"]

# Default date range (5 years)
DEFAULT_START = date(2020, 1, 1)
DEFAULT_END = date.today()


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Ingest historical market data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        "--symbols",
        nargs="+",
        help="List of symbols to ingest (default: AAPL MSFT GOOGL NVDA TSLA)"
    )

    parser.add_argument(
        "--universe",
        help="Load symbols from universe config file (e.g., swing_universe)"
    )

    parser.add_argument(
        "--start",
        type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(),
        default=DEFAULT_START,
        help="Start date (YYYY-MM-DD, default: 2020-01-01)"
    )

    parser.add_argument(
        "--end",
        type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(),
        default=DEFAULT_END,
        help="End date (YYYY-MM-DD, default: today)"
    )

    parser.add_argument(
        "--db-path",
        default="data/serenity.db",
        help="SQLite database path (default: data/serenity.db)"
    )

    parser.add_argument(
        "--parquet-dir",
        default="data/parquet",
        help="Parquet storage directory (default: data/parquet)"
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if data exists"
    )

    parser.add_argument(
        "--rate-limit",
        type=float,
        default=1.0,
        help="Rate limit in seconds between requests (default: 1.0)"
    )

    return parser.parse_args()


def get_symbols_from_universe(universe_name: str) -> list[str]:
    """Load symbols from universe configuration."""
    config = load_config()

    # Load universe config
    universe_path = Path(f"config/universes/{universe_name}.yaml")
    if not universe_path.exists():
        raise ValueError(f"Universe config not found: {universe_path}")

    import yaml
    with open(universe_path) as f:
        universe_config = yaml.safe_load(f)

    # Get base list
    base_list = universe_config.get("base_list", "sp500")

    # For now, return a subset since we don't have full SP500 list yet
    logger.warning(f"Universe '{universe_name}' specifies base_list='{base_list}'")
    logger.warning("Full base list loading not implemented yet, using default symbols")
    return DEFAULT_SYMBOLS


def main():
    """Main ingestion workflow."""
    args = parse_args()

    # Determine symbol list
    if args.symbols:
        symbols = args.symbols
        logger.info(f"Using command-line symbols: {symbols}")
    elif args.universe:
        symbols = get_symbols_from_universe(args.universe)
        logger.info(f"Loaded {len(symbols)} symbols from universe '{args.universe}'")
    else:
        symbols = DEFAULT_SYMBOLS
        logger.info(f"Using default test symbols: {symbols}")

    # Create data directories if needed
    Path(args.db_path).parent.mkdir(parents=True, exist_ok=True)
    Path(args.parquet_dir).mkdir(parents=True, exist_ok=True)

    # Initialize data pipeline
    logger.info("Initializing data pipeline...")
    provider = YFinanceProvider(
        rate_limit_seconds=args.rate_limit,
        max_retries=3,
        timeout_seconds=30
    )
    # Note: DataStore(clean_dir, db_path) - parquet dir first, db second
    store = DataStore(args.parquet_dir, args.db_path)
    cleaner = DataCleaner()
    service = DataService(provider, store, cleaner)

    # Ingest each symbol
    logger.info(f"Ingesting data from {args.start} to {args.end}")
    logger.info("=" * 60)

    success_count = 0
    failed_symbols = []

    for i, symbol in enumerate(symbols, 1):
        logger.info(f"[{i}/{len(symbols)}] Processing {symbol}...")

        # Check if data already exists (unless --force)
        if not args.force and store.has_symbol(symbol):
            metadata = store.get_metadata(symbol)
            logger.info(f"  ✓ Data exists: {metadata['bar_count']} bars "
                       f"({metadata['first_date']} to {metadata['last_date']})")
            logger.info(f"  ℹ Use --force to re-download")
            success_count += 1
            continue

        # Ingest data
        try:
            success = service.ingest(symbol, args.start, args.end)

            if success:
                metadata = store.get_metadata(symbol)
                logger.info(f"  ✓ Success: {metadata['bar_count']} bars ingested")
                success_count += 1
            else:
                logger.warning(f"  ✗ Failed: No data returned or all rows cleaned out")
                failed_symbols.append(symbol)

        except Exception as e:
            logger.error(f"  ✗ Error: {e}")
            failed_symbols.append(symbol)

    # Summary
    logger.info("=" * 60)
    logger.info(f"Ingestion complete: {success_count}/{len(symbols)} successful")

    if failed_symbols:
        logger.warning(f"Failed symbols: {', '.join(failed_symbols)}")

    # Show storage stats
    available = service.available_symbols()
    logger.info(f"\nTotal symbols in storage: {len(available)}")
    if available:
        logger.info(f"Symbols: {', '.join(sorted(available))}")


if __name__ == "__main__":
    main()
