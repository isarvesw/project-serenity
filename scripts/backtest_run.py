#!/usr/bin/env python3
"""Run a backtest for Serenity trading system.

Default behavior (no args): Smoke test with 5 stocks, 1 year.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime
from pathlib import Path

# Add src to path so we can import serenity
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from serenity.analytics.charts import plot_backtest_results
from serenity.analytics.reports import format_metrics_report
from serenity.backtest.engine import BacktestEngine
from serenity.backtest.simulator import FillSimulator
from serenity.config.loader import load_config
from serenity.data.providers.yfinance_provider import YFinanceProvider
from serenity.data.storage import DataStore
from serenity.data.serving import DataService
from serenity.risk.engine import RiskEngine
from serenity.strategy.registry import StrategyRegistry
from serenity.strategy.swing_trend import SwingTrend


def setup_logging(level: str = "INFO") -> None:
    """Configure logging for the script."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run a Serenity backtest",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "--strategy",
        type=str,
        default="swing_trend",
        help="Strategy to backtest (must be enabled in config)",
    )

    parser.add_argument(
        "--symbols",
        type=str,
        nargs="+",
        default=["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"],
        help="List of stock symbols to backtest",
    )

    parser.add_argument(
        "--start-date",
        type=str,
        default="2023-01-01",
        help="Backtest start date (YYYY-MM-DD)",
    )

    parser.add_argument(
        "--end-date",
        type=str,
        default="2023-12-31",
        help="Backtest end date (YYYY-MM-DD)",
    )

    parser.add_argument(
        "--config-dir",
        type=str,
        default="config",
        help="Path to config directory",
    )

    parser.add_argument(
        "--data-dir",
        type=str,
        default="data",
        help="Path to data directory",
    )

    parser.add_argument(
        "--results-dir",
        type=str,
        default="data/results",
        help="Directory to save backtest results and charts",
    )

    parser.add_argument(
        "--ingest",
        action="store_true",
        help="Fetch fresh data before backtesting",
    )

    parser.add_argument(
        "--show-charts",
        action="store_true",
        help="Display charts interactively (in addition to saving)",
    )

    return parser.parse_args()


def main() -> int:
    """Main entry point for backtest runner."""
    args = parse_args()

    # Setup logging
    setup_logging()
    logger = logging.getLogger(__name__)

    # Parse dates
    try:
        start_date = datetime.strptime(args.start_date, "%Y-%m-%d").date()
        end_date = datetime.strptime(args.end_date, "%Y-%m-%d").date()
    except ValueError as e:
        logger.error(f"Invalid date format: {e}")
        return 1

    logger.info("=" * 60)
    logger.info("SERENITY BACKTEST RUNNER")
    logger.info("=" * 60)
    logger.info(f"Strategy: {args.strategy}")
    logger.info(f"Symbols: {args.symbols}")
    logger.info(f"Date Range: {start_date} to {end_date}")
    logger.info(f"Config Dir: {args.config_dir}")
    logger.info("")

    # Load configuration
    logger.info("Loading configuration...")
    try:
        config = load_config(Path(args.config_dir))
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return 1

    # Verify strategy exists and is enabled
    if args.strategy not in config.strategies:
        logger.error(f"Strategy '{args.strategy}' not found in config")
        logger.info(f"Available strategies: {list(config.strategies.keys())}")
        return 1

    strategy_config = config.strategies[args.strategy]
    if not strategy_config.enabled:
        logger.error(f"Strategy '{args.strategy}' is disabled in config")
        return 1

    # Initialize data layer
    logger.info("Initializing data layer...")
    project_root = Path(__file__).parent.parent
    paths = config.settings.paths.resolve(project_root)

    provider = YFinanceProvider()
    store = DataStore(clean_dir=paths.clean_dir, db_path=paths.db_path)
    data_service = DataService(provider=provider, store=store)

    # Ingest data if requested or if symbols are missing
    if args.ingest:
        logger.info("Ingesting data...")
        results = data_service.ingest_multiple(args.symbols, start_date, end_date)
        success_count = sum(1 for v in results.values() if v)
        logger.info(f"Ingestion complete: {success_count}/{len(args.symbols)} succeeded")
    else:
        # Check which symbols are available
        available = data_service.available_symbols()
        missing = [s for s in args.symbols if s not in available]
        if missing:
            logger.warning(f"Missing data for: {missing}")
            logger.info("Run with --ingest to fetch data")
            logger.info("Continuing with available symbols only...")
            args.symbols = [s for s in args.symbols if s in available]

        if not args.symbols:
            logger.error("No symbols with data available. Run with --ingest.")
            return 1

    # Load market data
    logger.info(f"Loading data for {len(args.symbols)} symbols...")
    data = data_service.get_multi_bars(args.symbols, start_date, end_date)

    if not data:
        logger.error("No data loaded. Cannot run backtest.")
        return 1

    logger.info(f"Loaded {len(data)} symbols")

    # Initialize strategy
    logger.info(f"Initializing strategy: {args.strategy}...")
    strategy_instance = None

    if args.strategy in ["swing_trend", "swing_trend_test"]:
        strategy_instance = SwingTrend(strategy_config)
    else:
        logger.error(f"Strategy '{args.strategy}' not implemented yet")
        return 1

    registry = StrategyRegistry()
    registry.register(strategy_instance)

    # Initialize risk engine
    logger.info("Initializing risk engine...")
    initial_equity = config.settings.account.initial_equity
    risk_engine = RiskEngine(config.risk, initial_equity)

    # Initialize backtest engine
    logger.info("Initializing backtest engine...")
    fill_simulator = FillSimulator(config.backtest.slippage, config.backtest.commissions)
    backtest_engine = BacktestEngine(
        strategies=[strategy_instance],
        risk_engine=risk_engine,
        fill_simulator=fill_simulator,
        initial_equity=initial_equity,
    )

    # Run backtest
    logger.info("")
    logger.info("=" * 60)
    logger.info("RUNNING BACKTEST")
    logger.info("=" * 60)

    try:
        result = backtest_engine.run(data, start_date, end_date)
    except Exception as e:
        logger.exception("Backtest failed with error:")
        return 1

    # Print results
    logger.info("")
    logger.info("=" * 60)
    logger.info("BACKTEST COMPLETE")
    logger.info("=" * 60)
    print()
    print(format_metrics_report(result))
    print()

    # Save charts
    results_dir = Path(args.results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Saving charts to {results_dir}...")
    try:
        plot_backtest_results(
            result,
            save_dir=results_dir,
            show=args.show_charts,
        )
        logger.info("Charts saved:")
        logger.info(f"  - {results_dir / 'equity_curve.png'}")
        logger.info(f"  - {results_dir / 'drawdown.png'}")
        logger.info(f"  - {results_dir / 'r_distribution.png'}")
    except Exception as e:
        logger.error(f"Failed to save charts: {e}")
        return 1

    logger.info("")
    logger.info("✓ Backtest complete!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
