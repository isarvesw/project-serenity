#!/usr/bin/env python3
"""Run a parameter sweep grid experiment for Serenity.

Reads a grid YAML (e.g. config/strategies/pullback/pullback_flatgrid.yaml),
generates all parameter combinations, runs a backtest for each, and writes
a summary CSV ranked by expectancy.

Example:
    PYTHONPATH=src python cli/grid_runner.py \\
        --grid config/strategies/pullback/pullback_flatgrid.yaml \\
        --universe liquid_sp500 \\
        --start-date 2021-01-01 --end-date 2023-12-31
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from serenity.analytics import update_manifest, write_manifest
from serenity.config.grid_loader import generate_combos, load_grid_config
from serenity.config.loader import load_config
from serenity.domain import RiskEngine, UniverseBuilder
from serenity.domain.market.regime import detect_regime
from serenity.domain.strategies.pullback import PullbackStrategy
from serenity.domain.universe.builder import load_universe_config
from serenity.execution import BacktestEngine, FillSimulator
from serenity.platform import DataService, DataStore, YFinanceProvider

# Maps strategy config names to their implementation classes.
# Update when new strategies are added.
STRATEGY_CLASSES = {
    "pullback_m001": PullbackStrategy,
    "pullback_m002": PullbackStrategy,
    "pullback_m003": PullbackStrategy,
}


def setup_logging(level: str = "WARNING") -> None:
    """Configure logging — default WARNING to keep grid output clean."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a Serenity parameter sweep grid experiment",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "--grid",
        type=str,
        required=True,
        help="Path to grid YAML config (e.g. config/strategies/pullback/pullback_flatgrid.yaml)",
    )

    symbol_group = parser.add_mutually_exclusive_group()
    symbol_group.add_argument(
        "--symbols",
        type=str,
        nargs="+",
        help="Explicit list of symbols",
    )
    symbol_group.add_argument(
        "--universe",
        type=str,
        help="Universe config name (e.g. liquid_sp500)",
    )

    parser.add_argument("--start-date", type=str, default="2021-01-01")
    parser.add_argument("--end-date", type=str, default="2023-12-31")
    parser.add_argument("--config-dir", type=str, default="config")
    parser.add_argument(
        "--results-dir",
        type=str,
        default="output/grid",
        help="Base directory for grid results. Each run saved to <results-dir>/<grid-name>/YYYYMMDD_HHMMSS/",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="WARNING",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level (default WARNING keeps output clean during sweeps)",
    )
    parser.add_argument(
        "--sort-by",
        type=str,
        default="expectancy_r",
        choices=["expectancy_r", "total_return_pct", "sharpe_ratio", "profit_factor", "max_drawdown_pct"],
        help="Metric to sort results by (descending, except max_drawdown_pct which sorts ascending)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="Print top N combos to console (0 = all)",
    )

    return parser.parse_args()


def _metrics_to_row(combo_id: int, axis_dict: dict, metrics) -> dict:
    """Convert a combo's axis values and metrics to a flat dict for the summary CSV."""
    row: dict = {"combo_id": f"{combo_id:04d}"}
    # Axis values — use last segment of dotted key as column name
    for key, val in axis_dict.items():
        col = key.split(".")[-1]
        row[col] = val
    # Key metrics
    row["total_return_pct"] = round(metrics.total_return_pct, 2)
    row["max_drawdown_pct"] = round(metrics.max_drawdown_pct, 2)
    row["sharpe_ratio"] = round(metrics.sharpe_ratio, 3)
    row["total_trades"] = metrics.total_trades
    row["win_rate"] = round(metrics.win_rate, 3)
    row["expectancy_r"] = round(metrics.expectancy_r, 3)
    row["profit_factor"] = round(metrics.profit_factor, 3)
    return row


def main() -> int:
    args = parse_args()
    setup_logging(args.log_level)

    # Use a separate console logger so grid progress always shows regardless of log level
    console = logging.getLogger("grid_runner")
    console.setLevel(logging.INFO)
    if not console.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        console.addHandler(handler)
    console.propagate = False

    # Parse dates
    try:
        start_date = datetime.strptime(args.start_date, "%Y-%m-%d").date()
        end_date = datetime.strptime(args.end_date, "%Y-%m-%d").date()
    except ValueError as e:
        console.error(f"Invalid date: {e}")
        return 1

    # Load main config
    config = load_config(Path(args.config_dir))
    project_root = Path(__file__).parent.parent
    paths = config.settings.paths.resolve(project_root)

    # Load grid config
    grid_path = Path(args.grid)
    if not grid_path.exists():
        console.error(f"Grid config not found: {grid_path}")
        return 1
    grid_cfg = load_grid_config(grid_path)

    # Resolve base strategy
    base_name = grid_cfg.base_strategy
    if base_name not in config.strategies:
        console.error(f"Base strategy '{base_name}' not found in config")
        return 1
    base_strategy_cfg = config.strategies[base_name]
    strategy_cls = STRATEGY_CLASSES.get(base_name)
    if strategy_cls is None:
        console.error(f"No implementation registered for '{base_name}'")
        return 1

    # Generate combos
    combos = generate_combos(grid_cfg, base_strategy_cfg, config_dir=Path(args.config_dir))
    console.info(f"Grid: {grid_cfg.base_strategy} — {len(combos)} combos")
    console.info(f"Date range: {start_date} → {end_date}")

    # Initialize data layer
    provider = YFinanceProvider()
    store = DataStore(clean_dir=paths.clean_dir, db_path=paths.db_path)
    data_service = DataService(provider=provider, store=store)

    # Resolve symbols
    restricted = set(config.restricted.symbols)
    ethical = config.ethical_denylist.all_symbols()
    excluded = restricted | ethical

    if args.universe:
        universe_cfg = load_universe_config(args.universe, args.config_dir)
        builder = UniverseBuilder(
            data_service,
            restricted_symbols=list(restricted),
            ethical_symbols=list(ethical),
        )
        symbols = builder.build_from_available(universe_cfg)
        if not symbols:
            console.error(f"Universe '{args.universe}' produced no symbols")
            return 1
    elif args.symbols:
        symbols = [s for s in args.symbols if s not in excluded]
    else:
        console.error("Specify --symbols or --universe")
        return 1

    console.info(f"Symbols: {len(symbols)}")

    # Load market data (shared across all combos)
    max_lookback = base_strategy_cfg.parameters.get("lookback_days", 120)
    lookback_buffer = int(max_lookback * 1.5)
    data_start = start_date - timedelta(days=lookback_buffer)
    data = data_service.get_multi_bars(symbols, data_start, end_date)
    if not data:
        console.error("No data loaded")
        return 1
    console.info(f"Data loaded: {len(data)} symbols")

    # Load SPY for regime filter
    spy_df: pd.DataFrame | None = None
    if "SPY" in data_service.available_symbols():
        spy_start = start_date - timedelta(days=365)
        spy_df = data_service.get_bars("SPY", spy_start, end_date)
        if spy_df is not None and spy_df.empty:
            spy_df = None

    # Load VIX
    vix_data: pd.DataFrame | None = None
    vix_path = Path(paths.clean_dir) / "VIX.parquet"
    if vix_path.exists():
        vix_data = pd.read_parquet(vix_path)

    # Results directory
    run_start = datetime.now()
    results_dir = (
        Path(args.results_dir)
        / grid_path.stem
        / run_start.strftime("%Y%m%d_%H%M%S")
    )
    results_dir.mkdir(parents=True, exist_ok=True)

    # Write manifest at run start (status=in_progress)
    # strategy_cfg is None for grid_sweep — no single config defines the run.
    manifest_path = results_dir / "manifest.yaml"
    write_manifest(
        path=manifest_path,
        run_type="grid_sweep",
        model_name=base_name,
        overlays=[],
        strategy_cfg=None,
        risk_cfg=config.risk,
        run_params={
            "start_date": str(start_date),
            "end_date": str(end_date),
            "universe": args.universe if args.universe else None,
            "symbols_count": len(symbols),
            "grid_path": str(grid_path),
        },
    )

    # Run all combos
    rows = []
    initial_equity = config.settings.account.initial_equity

    console.info(f"\nRunning {len(combos)} combos...")
    console.info("-" * 60)

    for i, (axis_dict, strategy_cfg) in enumerate(combos, start=1):
        strategy = strategy_cls(strategy_cfg)

        risk_engine = RiskEngine(config.risk, initial_equity)
        fill_simulator = FillSimulator(config.backtest.slippage, config.backtest.commissions)
        engine = BacktestEngine(
            strategies=[strategy],
            risk_engine=risk_engine,
            fill_simulator=fill_simulator,
            initial_equity=initial_equity,
            track_wash_sales=False,  # disable for grid runs — noise
        )

        t0 = time.monotonic()
        try:
            result = engine.run(data, start_date, end_date, vix_data=vix_data, spy_data=spy_df)
        except Exception as e:
            console.warning(f"  [{i:04d}/{len(combos):04d}] ERROR: {e}")
            continue
        elapsed = time.monotonic() - t0

        row = _metrics_to_row(i, axis_dict, result.metrics)
        rows.append(row)

        # Brief progress line: combo_id, key param overrides, expectancy
        param_str = " ".join(f"{k.split('.')[-1]}={v}" for k, v in axis_dict.items())
        console.info(
            f"  [{i:04d}/{len(combos):04d}] {param_str:<60} "
            f"E(R)={row['expectancy_r']:+.3f} "
            f"DD={row['max_drawdown_pct']:.1f}% "
            f"T={row['total_trades']} "
            f"({elapsed:.1f}s)"
        )

    console.info("-" * 60)
    console.info(f"Completed: {len(rows)}/{len(combos)} combos\n")

    if not rows:
        console.error("All combos failed")
        return 1

    # Build summary DataFrame and save
    summary_df = pd.DataFrame(rows)

    ascending = args.sort_by == "max_drawdown_pct"
    summary_df = summary_df.sort_values(args.sort_by, ascending=ascending).reset_index(drop=True)

    summary_csv = results_dir / "summary.csv"
    summary_df.to_csv(summary_csv, index=False)
    console.info(f"Summary saved: {summary_csv} ({len(rows)} rows)")

    # Update manifest with completed status and grid summary
    top_row = summary_df.iloc[0].to_dict() if not summary_df.empty else {}
    # Separate the metric columns from param columns for top_combo
    metric_cols = {"combo_id", "total_return_pct", "max_drawdown_pct", "sharpe_ratio",
                   "total_trades", "win_rate", "expectancy_r", "profit_factor"}
    top_params = {k: v for k, v in top_row.items() if k not in metric_cols}
    top_combo: dict = {
        "expectancy_r": round(float(top_row.get("expectancy_r", 0.0)), 4),
        "params": top_params,
    }
    combos_failed = len(combos) - len(rows)
    update_manifest(
        manifest_path,
        status="completed",
        results={
            "combos_run": len(rows),
            "combos_failed": combos_failed,
            "top_combo": top_combo,
            "summary_csv": str(summary_csv),
        },
    )

    # Print top N
    n = args.top if args.top > 0 else len(summary_df)
    top = summary_df.head(n)
    console.info(f"\nTop {n} combos by {args.sort_by}:")
    console.info(top.to_string(index=False))
    console.info("")

    return 0


if __name__ == "__main__":
    sys.exit(main())
