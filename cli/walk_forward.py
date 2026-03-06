#!/usr/bin/env python3
"""Walk-forward validation for Serenity strategies.

Runs rolling IS/OOS windows to detect overfitting and validate edge robustness.

Example:
    PYTHONPATH=src python cli/walk_forward.py \\
        --strategy pullback_m003 \\
        --universe liquid_sp500 \\
        --start-date 2020-01-01 \\
        --end-date 2023-12-31 \\
        --is-months 12 \\
        --oos-months 6
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from serenity.analytics import update_manifest, write_manifest
from serenity.config.loader import load_config
from serenity.config.models import WalkForwardConfig
from serenity.domain import RiskEngine, UniverseBuilder
from serenity.domain.strategies.pullback import PullbackStrategy
from serenity.domain.universe.builder import load_universe_config
from serenity.execution import BacktestEngine, FillSimulator
from serenity.execution.backtest.walk_forward import WalkForwardResult, WalkForwardTester
from serenity.platform import DataService, DataStore, YFinanceProvider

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


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Walk-forward validation for Serenity strategies",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--strategy", required=True, help="Strategy name (e.g. pullback_v3)")

    sym = p.add_mutually_exclusive_group()
    sym.add_argument("--symbols", nargs="+")
    sym.add_argument("--universe", default="liquid_sp500")

    p.add_argument("--start-date", default="2020-01-01")
    p.add_argument("--end-date", default="2023-12-31")
    p.add_argument("--is-months", type=int, default=12, help="In-sample window (months)")
    p.add_argument("--oos-months", type=int, default=6, help="Out-of-sample window (months)")
    p.add_argument("--step-months", type=int, default=6, help="Step size between windows (months)")
    p.add_argument("--config-dir", default="config")
    p.add_argument(
        "--results-dir", default="output/walk_forward",
        help="Base directory for results. Each run saved to <results-dir>/<strategy>/<timestamp>/"
    )
    p.add_argument("--log-level", default="WARNING", choices=["DEBUG","INFO","WARNING","ERROR"])
    return p.parse_args()


def months_to_days(months: int) -> int:
    return int(months * 30.44)


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console = logging.getLogger("walk_forward")
    console.setLevel(logging.INFO)
    if not console.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("%(message)s"))
        console.addHandler(h)
    console.propagate = False

    try:
        start_date = date.fromisoformat(args.start_date)
        end_date = date.fromisoformat(args.end_date)
    except ValueError as e:
        console.error(f"Invalid date: {e}")
        return 1

    config = load_config(Path(args.config_dir))
    project_root = Path(__file__).parent.parent
    paths = config.settings.paths.resolve(project_root)

    strategy_name = args.strategy
    if strategy_name not in config.strategies:
        console.error(f"Strategy '{strategy_name}' not found in config")
        return 1
    if strategy_name not in STRATEGY_CLASSES:
        console.error(f"No implementation for '{strategy_name}'")
        return 1

    strategy_cfg = config.strategies[strategy_name]
    strategy_cls = STRATEGY_CLASSES[strategy_name]

    # WalkForward window config
    wf_config = WalkForwardConfig(
        is_window_days=months_to_days(args.is_months),
        oos_window_days=months_to_days(args.oos_months),
        step_days=months_to_days(args.step_months),
    )

    # Data layer
    provider = YFinanceProvider()
    store = DataStore(clean_dir=paths.clean_dir, db_path=paths.db_path)
    data_service = DataService(provider=provider, store=store)

    # Symbols
    restricted = set(config.restricted.symbols)
    ethical = config.ethical_denylist.all_symbols()
    excluded = restricted | ethical

    if args.universe:
        universe_cfg = load_universe_config(args.universe, args.config_dir)
        builder = UniverseBuilder(data_service, restricted_symbols=list(restricted), ethical_symbols=list(ethical))
        symbols = builder.build_from_available(universe_cfg)
        if not symbols:
            console.error(f"Universe '{args.universe}' produced no symbols")
            return 1
    else:
        symbols = [s for s in args.symbols if s not in excluded]

    console.info(f"Strategy: {strategy_name}")
    console.info(f"Universe: {len(symbols)} symbols")
    console.info(f"Windows: IS={args.is_months}mo, OOS={args.oos_months}mo, step={args.step_months}mo")
    console.info(f"Full range: {start_date} → {end_date}")

    # Load data with lookback buffer
    max_lookback = strategy_cfg.parameters.get("lookback_days", 120)
    lookback_buffer = int(max_lookback * 1.5)
    data_start = start_date - timedelta(days=lookback_buffer)
    data = data_service.get_multi_bars(symbols, data_start, end_date)
    console.info(f"Data loaded: {len(data)} symbols")

    # Load SPY for regime detection (extra year for 200MA warm-up)
    spy_df: pd.DataFrame | None = None
    spy_start = start_date - timedelta(days=365)
    spy_df = data_service.get_bars("SPY", spy_start, end_date)
    if spy_df is not None and not spy_df.empty:
        console.info(f"SPY loaded for regime filter: {len(spy_df)} bars")
    else:
        spy_df = None
        console.info("SPY not available — regime filter inactive")

    # Load VIX for choppy_bull regime detection
    from pathlib import Path as _Path
    vix_df: pd.DataFrame | None = None
    vix_path = _Path(paths.clean_dir) / "VIX.parquet"
    if vix_path.exists():
        import pandas as _pd
        vix_df = _pd.read_parquet(vix_path)
        console.info(f"VIX loaded for choppy_bull regime: {len(vix_df)} bars")
    else:
        console.info("VIX data not found — choppy_bull regime inactive")
    console.info("")

    # Build tester
    strategy = strategy_cls(strategy_cfg)
    initial_equity = config.settings.account.initial_equity
    tester = WalkForwardTester(
        strategies=[strategy],
        risk_config=config.risk,
        backtest_config=config.backtest,
        initial_equity=initial_equity,
    )
    # Patch wf_config into backtest_config for this run
    config.backtest.walk_forward = wf_config

    # Generate windows manually to print preview
    windows_preview = []
    cur = start_date
    wid = 1
    while True:
        is_s = cur
        is_e = is_s + timedelta(days=wf_config.is_window_days)
        oos_s = is_e + timedelta(days=1)
        oos_e = oos_s + timedelta(days=wf_config.oos_window_days)
        if oos_s > end_date:
            break
        oos_e = min(oos_e, end_date)
        windows_preview.append((wid, is_s, is_e, oos_s, oos_e))
        wid += 1
        cur += timedelta(days=wf_config.step_days)

    console.info(f"Windows ({len(windows_preview)} total):")
    for w in windows_preview:
        console.info(f"  W{w[0]}: IS {w[1]}→{w[2]} | OOS {w[3]}→{w[4]}")
    console.info("")

    # Create per-run results directory and write manifest before running
    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.results_dir) / strategy_name / ts
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.yaml"
    write_manifest(
        path=manifest_path,
        run_type="walk_forward",
        model_name=strategy_name,
        overlays=[],
        strategy_cfg=strategy_cfg,
        risk_cfg=config.risk,
        run_params={
            "start_date": str(start_date),
            "end_date": str(end_date),
            "universe": args.universe if args.universe else None,
            "symbols_count": len(symbols),
            "is_months": args.is_months,
            "oos_months": args.oos_months,
            "step_months": args.step_months,
            "windows": len(windows_preview),
        },
    )

    # Run
    result: WalkForwardResult = tester.run(data, start_date, end_date, spy_data=spy_df, vix_data=vix_df)

    # Print summary table
    df = result.summary_dataframe()
    console.info("\n=== Walk-Forward Summary ===")
    console.info(df.to_string(index=False))
    console.info(f"\nAvg OOS E(R):       {result.avg_oos_expectancy:+.3f}R")
    console.info(f"Avg degradation:     {result.avg_degradation_ratio:.2f}x" if result.avg_degradation_ratio else "Avg degradation: n/a")
    console.info(f"All OOS profitable:  {result.all_oos_profitable}")

    # Save summary CSV to per-run directory
    out_file = out_dir / f"wf_summary.csv"
    df.to_csv(out_file, index=False)
    console.info(f"\nSaved: {out_file}")

    # Update manifest with results
    update_manifest(
        manifest_path,
        status="completed",
        results={
            "windows": len(windows_preview),
            "avg_oos_expectancy_r": round(float(result.avg_oos_expectancy), 4),
            "all_oos_profitable": bool(result.all_oos_profitable),
            "summary_csv": str(out_file),
        },
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
