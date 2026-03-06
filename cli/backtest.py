#!/usr/bin/env python3
"""Run a backtest for Serenity trading system.

Default behavior (no args): Run all enabled strategies, 1 year.
Pass --strategy <name> to run a single specific strategy.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

# Add src to path so we can import serenity
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from serenity.analytics import update_manifest, write_manifest
from serenity.analytics.charts import plot_backtest_results
from serenity.analytics.reports import format_metrics_report
from serenity.execution import BacktestEngine
from serenity.execution import FillSimulator
from serenity.config.loader import load_config
from serenity.config.overlay import apply_overlays, load_overlay
from serenity.platform import YFinanceProvider
from serenity.platform import DataStore
from serenity.platform import DataService
from serenity.domain import RiskEngine, UniverseBuilder
from serenity.domain.universe.builder import load_universe_config
from serenity.domain.strategies.pullback import PullbackStrategy

# Registry mapping config names to strategy classes.
# Add new strategies here as they are implemented.
STRATEGY_CLASSES = {
    "pullback_m001": PullbackStrategy,
    "pullback_m002": PullbackStrategy,
    "pullback_m003": PullbackStrategy,
    "pullback_m003_h01": PullbackStrategy,
    "pullback_m003_h02": PullbackStrategy,
    "pullback_m003_h03": PullbackStrategy,
    "pullback_m003_h04": PullbackStrategy,
    "pullback_m003_h01_2": PullbackStrategy,
    "pullback_m003_h05": PullbackStrategy,
    "pullback_m003_h06": PullbackStrategy,
    "pullback_m003_h07a": PullbackStrategy,
    "pullback_m003_h07b": PullbackStrategy,
}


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
        default=None,
        help=(
            "Single strategy to backtest (must be enabled in config). "
            "If omitted, all enabled strategies run simultaneously."
        ),
    )

    symbol_group = parser.add_mutually_exclusive_group()
    symbol_group.add_argument(
        "--symbols",
        type=str,
        nargs="+",
        help="Explicit list of symbols to backtest",
    )
    symbol_group.add_argument(
        "--universe",
        type=str,
        help="Universe config name — uses locally available data filtered by "
             "universe rules (e.g. liquid_sp500). Recommended for production-like runs.",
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
        default="output/backtest",
        help="Base directory for results. Each run is saved to "
             "output/backtest/<strategy>/YYYYMMDD-HHMM_<start>_<end>/",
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

    parser.add_argument(
        "--overlay",
        type=str,
        action="append",
        metavar="NAME",
        dest="overlays",
        help=(
            "Apply an overlay patch to the strategy config. "
            "NAME is relative to config/overlays/ without .yaml extension "
            "(e.g. --overlay stops/atr_stop). "
            "Requires --strategy. Can be specified multiple times."
        ),
    )

    return parser.parse_args()


def resolve_strategies(args, config, logger) -> list | None:
    """
    Resolve which strategy instances to run.

    If --strategy is given, run only that one.
    Otherwise, run all enabled strategies that have an implementation.

    Returns list of instantiated strategy objects, or None on error.
    """
    overlays = getattr(args, "overlays", None) or []

    if args.strategy is not None:
        # Single-strategy mode
        name = args.strategy
        if name not in config.strategies:
            logger.error(f"Strategy '{name}' not found in config")
            logger.info(f"Available: {list(config.strategies.keys())}")
            return None

        strategy_cfg = config.strategies[name]
        if not strategy_cfg.enabled:
            logger.error(f"Strategy '{name}' is disabled in config")
            return None

        cls = STRATEGY_CLASSES.get(name)
        if cls is None:
            logger.error(f"Strategy '{name}' has no implementation registered in STRATEGY_CLASSES")
            return None

        # Apply overlays if specified
        if overlays:
            try:
                patches = [load_overlay(o, args.config_dir) for o in overlays]
                strategy_cfg = apply_overlays(strategy_cfg, patches)
                logger.info(f"Overlays applied: {overlays}")
            except FileNotFoundError as e:
                logger.error(str(e))
                return None

        logger.info(f"Running single strategy: {name}")
        return [cls(strategy_cfg)]

    # Multi-strategy mode: run all enabled strategies with known implementations
    instances = []
    skipped = []
    for name, strategy_cfg in sorted(config.strategies.items()):
        if not strategy_cfg.enabled:
            continue
        cls = STRATEGY_CLASSES.get(name)
        if cls is None:
            skipped.append(name)
            continue
        instances.append(cls(strategy_cfg))

    if overlays:
        logger.warning("--overlay is ignored in multi-strategy mode (requires --strategy)")

    if skipped:
        logger.warning(f"Skipped strategies (no implementation): {skipped}")

    if not instances:
        logger.error("No enabled strategies with implementations found")
        return None

    names = [s.name() for s in instances]
    logger.info(f"Running {len(instances)} strategies: {names}")
    return instances


def main() -> int:
    """Main entry point for backtest runner."""
    args = parse_args()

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
    logger.info(f"Strategy: {args.strategy or 'all enabled'}")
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

    # Initialize data layer early — needed for universe resolution
    project_root = Path(__file__).parent.parent
    paths = config.settings.paths.resolve(project_root)
    provider = YFinanceProvider()
    store = DataStore(clean_dir=paths.clean_dir, db_path=paths.db_path)
    data_service = DataService(provider=provider, store=store)

    # Resolve symbol list — universe-driven or explicit
    restricted = set(config.restricted.symbols)
    ethical = config.ethical_denylist.all_symbols()
    excluded = restricted | ethical
    if ethical:
        logger.info(f"Ethical denylist active: {config.ethical_denylist.summary()}")

    if args.universe:
        logger.info(f"Resolving symbols from universe '{args.universe}'...")
        universe_cfg = load_universe_config(args.universe, args.config_dir)
        builder = UniverseBuilder(
            data_service,
            restricted_symbols=list(restricted),
            ethical_symbols=list(ethical),
        )
        args.symbols = builder.build_from_available(universe_cfg)
        if not args.symbols:
            logger.error(
                f"Universe '{args.universe}' produced no symbols. "
                "Run cli/ingest.py --universe first."
            )
            return 1
        logger.info(f"Universe resolved: {len(args.symbols)} symbols")
    elif args.symbols:
        # Explicit list — enforce both restriction lists
        if excluded:
            removed = [s for s in args.symbols if s in excluded]
            if removed:
                logger.warning(f"Excluded restricted/ethical symbols: {removed}")
            args.symbols = [s for s in args.symbols if s not in excluded]
    else:
        logger.error("Specify --symbols or --universe. Example: --universe liquid_sp500")
        return 1

    logger.info(f"Symbols: {len(args.symbols)}")

    # Load SPY data for regime filter (optional — graceful fallback if not ingested).
    import pandas as pd
    spy_df: pd.DataFrame | None = None
    available_symbols = data_service.available_symbols()
    if "SPY" in available_symbols:
        # Load a generous window so that regime detection has full MA history
        # even on the first day of the backtest.
        spy_start = start_date - timedelta(days=365)  # extra year for 200MA warm-up
        spy_df = data_service.get_bars("SPY", spy_start, end_date)
        if spy_df is not None and not spy_df.empty:
            logger.info(f"SPY data loaded for regime filter: {len(spy_df)} bars")
        else:
            logger.warning("SPY data query returned empty — regime filter inactive")
            spy_df = None
    else:
        logger.warning(
            "SPY data not found — regime filter inactive. "
            "Run: PYTHONPATH=src .venv/bin/python cli/ingest.py --symbols SPY --start 2018-01-01"
        )

    # Resolve strategies
    logger.info("Resolving strategies...")
    strategies = resolve_strategies(args, config, logger)
    if strategies is None:
        return 1

    # Ingest data if requested.
    # Extend the ingest start date to cover the lookback buffer so indicators
    # have sufficient history on the first day of the backtest.
    max_lookback = max(s.required_lookback_days for s in strategies)
    lookback_buffer_days = int(max_lookback * 1.5)  # calendar-day conversion
    data_start = start_date - timedelta(days=lookback_buffer_days)
    if args.ingest:
        logger.info(
            f"Ingesting data from {data_start} to {end_date} "
            f"(includes {max_lookback}-bar lookback buffer)..."
        )
        results = data_service.ingest_multiple(args.symbols, data_start, end_date)
        success_count = sum(1 for v in results.values() if v)
        logger.info(f"Ingestion complete: {success_count}/{len(args.symbols)} succeeded")
    else:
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

    # Load market data with lookback buffer for indicator warm-up.
    logger.info(
        f"Loading data for {len(args.symbols)} symbols "
        f"(with {max_lookback} bar lookback from {data_start})..."
    )
    data = data_service.get_multi_bars(args.symbols, data_start, end_date)

    if not data:
        logger.error("No data loaded. Cannot run backtest.")
        return 1

    logger.info(f"Loaded {len(data)} symbols")

    # Load VIX data for volatility adjustment (optional — active only if file exists).
    vix_path = Path(paths.clean_dir) / "VIX.parquet"
    vix_data: pd.DataFrame | None = None
    if vix_path.exists():
        vix_data = pd.read_parquet(vix_path)
        logger.info(f"VIX data loaded: {len(vix_data)} bars (volatility adjustment active)")
    else:
        logger.info("VIX data not found — volatility adjustment inactive. Run cli/fetch_vix.py.")

    # Initialize engines
    logger.info("Initializing risk engine...")
    initial_equity = config.settings.account.initial_equity
    risk_engine = RiskEngine(config.risk, initial_equity)

    logger.info("Initializing backtest engine...")
    fill_simulator = FillSimulator(config.backtest.slippage, config.backtest.commissions)
    backtest_engine = BacktestEngine(
        strategies=strategies,
        risk_engine=risk_engine,
        fill_simulator=fill_simulator,
        initial_equity=initial_equity,
        track_wash_sales=config.backtest.track_wash_sales,
    )

    # Create results directory before run so it exists even if the run crashes.
    #   <base>/<strategy>/YYYYMMDD_HHMMSS            ← in-progress
    #   <base>/<strategy>/YYYYMMDD_HHMMSS-HHMMSS     ← completed
    #   <base>/<strategy>/YYYYMMDD_HHMMSS-error      ← failed
    from datetime import datetime as _dt
    strategy_label = args.strategy or "all"
    run_start = _dt.now()
    results_dir = (
        Path(args.results_dir) / strategy_label / run_start.strftime("%Y%m%d_%H%M%S")
    )
    results_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Results directory: {results_dir}")

    # Write run manifest at start (status=in_progress)
    manifest_path = results_dir / "manifest.yaml"
    strategy_cfg_for_manifest = None
    if args.strategy is not None and strategies:
        # Retrieve the (possibly overlay-patched) config from the resolved strategy
        strategy_cfg_for_manifest = config.strategies.get(args.strategy)
    write_manifest(
        path=manifest_path,
        run_type="backtest",
        model_name=strategy_label,
        overlays=args.overlays or [],
        strategy_cfg=strategy_cfg_for_manifest,
        risk_cfg=config.risk,
        run_params={
            "start_date": str(start_date),
            "end_date": str(end_date),
            "universe": args.universe,
            "symbols_count": len(args.symbols),
        },
    )

    # Run backtest
    logger.info("")
    logger.info("=" * 60)
    logger.info("RUNNING BACKTEST")
    logger.info("=" * 60)

    try:
        result = backtest_engine.run(data, start_date, end_date, vix_data=vix_data, spy_data=spy_df)
    except Exception as e:
        logger.exception("Backtest failed with error:")
        update_manifest(manifest_path, status="failed", results={})
        error_dir = results_dir.parent / f"{run_start.strftime('%Y%m%d_%H%M%S')}-error"
        try:
            results_dir.rename(error_dir)
            logger.info(f"Results directory (failed): {error_dir}")
        except Exception:
            pass
        return 1

    run_end = _dt.now()

    # Update manifest with completed status and key metrics
    m = result.metrics
    update_manifest(
        manifest_path,
        status="completed",
        results={
            "expectancy_r": round(m.expectancy_r, 4),
            "total_return_pct": round(m.total_return_pct, 4),
            "sharpe_ratio": round(m.sharpe_ratio, 4),
            "max_drawdown_pct": round(m.max_drawdown_pct, 4),
            "total_trades": m.total_trades,
        },
    )

    # Print results
    logger.info("")
    logger.info("=" * 60)
    logger.info("BACKTEST COMPLETE")
    logger.info("=" * 60)
    print()
    print(format_metrics_report(result))
    print()

    # Output layout:
    #   <run>/summary.pdf         ← combined KPI report (root)
    #   <run>/details/charts/     ← equity curve, drawdown, R-dist PNGs
    #   <run>/details/data/       ← equity_curve.csv, trades.csv
    #   <run>/details/trades/     ← per-trade PNGs (written by plot_trades.py)
    details_dir = results_dir / "details"
    charts_dir = details_dir / "charts"
    data_dir = details_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    trades_df = result.trades_to_dataframe()
    if not trades_df.empty:
        trades_csv = data_dir / "trades.csv"
        trades_df.to_csv(trades_csv, index=False)
        logger.info(f"Trades saved: {trades_csv} ({len(trades_df)} rows)")

    if not result.equity_curve.empty:
        eq_csv = data_dir / "equity_curve.csv"
        result.equity_curve.to_csv(eq_csv, index=False)
        logger.info(f"Equity curve saved: {eq_csv}")

    logger.info(f"Saving charts to {charts_dir}...")
    try:
        plot_backtest_results(
            result,
            save_dir=charts_dir,
            show=args.show_charts,
            spy_df=spy_df,
            pdf_path=results_dir / "summary.pdf",
        )
        logger.info("Artifacts saved:")
        logger.info(f"  - {results_dir / 'summary.pdf'}")
        logger.info(f"  - {charts_dir / 'equity_curve.png'}")
        logger.info(f"  - {charts_dir / 'drawdown.png'}")
        logger.info(f"  - {charts_dir / 'r_distribution.png'}")
    except Exception as e:
        logger.error(f"Failed to save charts: {e}")
        return 1

    # Rename directory to include end time now that all files are written.
    final_name = f"{run_start.strftime('%Y%m%d_%H%M%S')}-{run_end.strftime('%H%M%S')}"
    final_dir = results_dir.parent / final_name
    try:
        results_dir.rename(final_dir)
        results_dir = final_dir
        logger.info(f"Results directory finalized: {results_dir}")
    except Exception as e:
        logger.warning(f"Could not rename results directory: {e}")

    logger.info("")
    logger.info("✓ Backtest complete!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
