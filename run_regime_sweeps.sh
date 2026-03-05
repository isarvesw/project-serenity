#!/bin/bash
# Regime-sliced grid sweeps for RF feature importance spike
# BT-1 (2021-2023) is already running (PID 39920) — this script runs BT-2, BT-3, BT-4
# Run from project root: bash run_regime_sweeps.sh

set -e
cd "$(dirname "$0")"

LOG_DIR="output/grid/sweep_logs"
mkdir -p "$LOG_DIR"

echo "[$(date)] Waiting for BT-1 (PID 39920) to finish..."
wait 39920 2>/dev/null || true
echo "[$(date)] BT-1 done."

echo "[$(date)] Starting BT-2: Recovery + Bull (2022-2024)..."
PYTHONPATH=src .venv/bin/python cli/grid_runner.py \
  --grid config/strategies/pullback/pullback_flatgrid.yaml \
  --universe liquid_sp500 \
  --start-date 2022-01-01 --end-date 2024-12-31 \
  2>&1 | tee "$LOG_DIR/bt2.log"
echo "[$(date)] BT-2 done."

echo "[$(date)] Starting BT-3: Pure Bull (2023-2024)..."
PYTHONPATH=src .venv/bin/python cli/grid_runner.py \
  --grid config/strategies/pullback/pullback_flatgrid.yaml \
  --universe liquid_sp500 \
  --start-date 2023-01-01 --end-date 2024-12-31 \
  2>&1 | tee "$LOG_DIR/bt3.log"
echo "[$(date)] BT-3 done."

echo "[$(date)] Starting BT-4: Full Period (2021-2024)..."
PYTHONPATH=src .venv/bin/python cli/grid_runner.py \
  --grid config/strategies/pullback/pullback_flatgrid.yaml \
  --universe liquid_sp500 \
  --start-date 2021-01-01 --end-date 2024-12-31 \
  2>&1 | tee "$LOG_DIR/bt4.log"
echo "[$(date)] BT-4 done."

echo "[$(date)] All regime sweeps complete. Check output/grid/pullback_flatgrid/ for results."
