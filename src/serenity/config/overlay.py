"""Overlay loader and deep-merge logic for Serenity config patches.

Overlays are partial config patches applied on top of a base strategy config.
They are strategy-agnostic — the same ATR stop overlay works for any strategy.

Overlay files live in config/overlays/{category}/{name}.yaml and patch
standard key paths (stop_rules.*, exit_rules.*, parameters.*).

Usage:
    overlay = load_overlay("stops/atr_stop", config_dir)
    patched_strategy = apply_overlay(strategy_cfg, overlay)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from serenity.config.models import StrategyConfig

# Key excluded from merge (overlay metadata only)
_METADATA_KEYS = {"description"}


def load_overlay(name: str, config_dir: Path | str) -> dict:
    """Load an overlay YAML file by short name.

    Args:
        name: Relative path without .yaml extension, e.g. 'stops/atr_stop'
        config_dir: Root config directory containing the overlays/ subdirectory.

    Returns:
        Dict of patch keys (metadata keys stripped).
    """
    path = Path(config_dir) / "overlays" / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Overlay not found: {path}")
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    return {k: v for k, v in data.items() if k not in _METADATA_KEYS}


def deep_merge(base: dict, patch: dict) -> dict:
    """Return a new dict that is base deep-merged with patch.

    Nested dicts are merged recursively. Non-dict values in patch override base.
    """
    result = dict(base)
    for key, val in patch.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = deep_merge(result[key], val)
        else:
            result[key] = val
    return result


def apply_overlay(strategy: StrategyConfig, overlay: dict) -> StrategyConfig:
    """Apply an overlay patch dict to a StrategyConfig.

    Returns a new StrategyConfig with the overlay merged in.
    The original strategy is not modified.
    """
    merged = deep_merge(strategy.model_dump(), overlay)
    return StrategyConfig(**merged)


def apply_overlays(strategy: StrategyConfig, overlays: list[dict]) -> StrategyConfig:
    """Apply a sequence of overlay patches in order.

    Later overlays win on conflicts.
    """
    result = strategy
    for overlay in overlays:
        result = apply_overlay(result, overlay)
    return result
