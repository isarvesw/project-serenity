"""Run manifest writer for pipeline-wide reproducibility.

Every backtest, grid sweep, and walk-forward run writes a manifest.yaml to
its results directory capturing the full specification of the run. This
provides an auditable, reproducible record of what was run and what resulted.

The manifest is write-only — there is no reader API. It is a reference
artifact saved alongside results.
"""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any

import yaml


def _make_run_id(ts: datetime.datetime) -> str:
    """Generate a run ID from a datetime: YYYYMMDD_HHMMSS."""
    return ts.strftime("%Y%m%d_%H%M%S")


def _serialize_value(v: Any) -> Any:
    """Recursively convert values that YAML cannot natively serialize.

    Handles: datetime.date, datetime.datetime, Path, numpy scalars,
    and nested dicts/lists. All other types are passed through unchanged.
    """
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()
    if isinstance(v, Path):
        return str(v)
    if isinstance(v, dict):
        return {k: _serialize_value(val) for k, val in v.items()}
    if isinstance(v, list):
        return [_serialize_value(item) for item in v]
    # numpy scalar types (float64, int64, etc.) — convert to native Python
    type_name = type(v).__module__
    if type_name == "numpy" or type_name.startswith("numpy."):
        return v.item()
    return v


def _cfg_to_dict(cfg: Any) -> dict | None:
    """Serialize a Pydantic v2 model to a plain dict safe for YAML.

    Returns None if cfg is None (e.g. grid_sweep has no single strategy cfg).
    """
    if cfg is None:
        return None
    raw = cfg.model_dump()
    return _serialize_value(raw)


def write_manifest(
    path: Path,
    run_type: str,
    model_name: str,
    overlays: list[str],
    strategy_cfg: Any,
    risk_cfg: Any,
    run_params: dict,
) -> None:
    """Write manifest.yaml at run start with status=in_progress.

    Args:
        path: Full path to the manifest.yaml file (e.g. results_dir / "manifest.yaml").
        run_type: One of "backtest", "grid_sweep", "walk_forward", "paper", "live".
        model_name: Strategy/model name (e.g. "pullback_m003").
        overlays: List of overlay names applied, or [] for a pure model run.
        strategy_cfg: Pydantic StrategyConfig instance, or None (for grid_sweep).
        risk_cfg: Pydantic RiskConfig instance.
        run_params: Arbitrary dict of run-specific parameters (dates, universe, etc.).
    """
    now = datetime.datetime.now()
    run_id = _make_run_id(now)
    timestamp = now.isoformat(timespec="seconds")

    doc: dict = {
        "run_id": run_id,
        "run_type": run_type,
        "timestamp": timestamp,
        "status": "in_progress",
        "model": {
            "name": model_name,
            "overlays": overlays,
            "config": _cfg_to_dict(strategy_cfg),
        },
        "risk_config": _cfg_to_dict(risk_cfg),
        "run_params": _serialize_value(run_params),
        "results": None,
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        yaml.dump(doc, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)


def update_manifest(path: Path, status: str, results: dict) -> None:
    """Update manifest.yaml at run end with final status and results.

    Reads the existing manifest, updates status and results fields, and
    rewrites the file. If the manifest does not exist (e.g. write_manifest
    was never called due to an early failure), this is a no-op with a
    logged warning.

    Args:
        path: Full path to the manifest.yaml file.
        status: Final status — "completed" or "failed".
        results: Dict of result metrics. Pass {} on failure.
    """
    if not path.exists():
        import logging
        logging.getLogger(__name__).warning(
            "update_manifest: manifest not found at %s — skipping update", path
        )
        return

    with path.open("r", encoding="utf-8") as fh:
        doc = yaml.safe_load(fh) or {}

    doc["status"] = status
    doc["results"] = _serialize_value(results) if results else None

    with path.open("w", encoding="utf-8") as fh:
        yaml.dump(doc, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)
