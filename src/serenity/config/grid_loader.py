"""Grid config loader and combo generator for parameter sweep experiments."""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Any

import yaml

from serenity.config.models import GridConfig, StrategyConfig

# Axis key prefix that identifies overlay axes (e.g. "overlay.stop")
_OVERLAY_PREFIX = "overlay."


def load_grid_config(path: Path | str) -> GridConfig:
    """Load a grid YAML file and return a GridConfig."""
    path = Path(path)
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    return GridConfig(**data)


def _set_nested(d: dict, dotted_path: str, value: Any) -> None:
    """Set a value in a nested dict using a dotted key path.

    Example: _set_nested(d, "parameters.ma_period", 100)
    """
    parts = dotted_path.split(".")
    node = d
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


def generate_combos(
    grid_config: GridConfig,
    base_strategy: StrategyConfig,
    config_dir: Path | str | None = None,
) -> list[tuple[dict[str, Any], StrategyConfig]]:
    """Generate all parameter combinations for a grid experiment.

    Handles two types of axes:
    - Parameter axes (e.g. "parameters.ma_period"): applied via dotted-path override
    - Overlay axes (e.g. "overlay.stop"): loaded from config/overlays/ and deep-merged

    Overlay axes require config_dir to be provided.

    Args:
        grid_config: Parsed GridConfig with axes to sweep.
        base_strategy: Base StrategyConfig to override per combo.
        config_dir: Root config directory. Required when grid has overlay.* axes.

    Returns:
        List of (axis_values_dict, StrategyConfig) tuples — one per combo.
        axis_values_dict maps axis key → value chosen for this combo (for reporting).
    """
    if not grid_config.axes:
        return [({}, base_strategy)]

    # Separate overlay axes from parameter axes
    overlay_keys = [k for k in grid_config.axes if k.startswith(_OVERLAY_PREFIX)]
    param_keys = [k for k in grid_config.axes if not k.startswith(_OVERLAY_PREFIX)]

    if overlay_keys and config_dir is None:
        raise ValueError(
            f"Grid has overlay axes {overlay_keys} but config_dir is not provided. "
            "Pass config_dir to generate_combos() to load overlay files."
        )

    keys = list(grid_config.axes.keys())
    value_lists = [grid_config.axes[k] for k in keys]

    combos = []
    for combo_values in itertools.product(*value_lists):
        axis_dict = dict(zip(keys, combo_values))

        # Apply parameter overrides to a fresh copy of the base config
        base_dict = base_strategy.model_dump()
        for k in param_keys:
            _set_nested(base_dict, k, axis_dict[k])
        strategy_cfg = StrategyConfig(**base_dict)

        # Apply overlay patches in declaration order
        if overlay_keys:
            from serenity.config.overlay import apply_overlay, load_overlay

            for k in overlay_keys:
                overlay_name = axis_dict[k]
                if overlay_name and overlay_name != "none":
                    overlay = load_overlay(overlay_name, config_dir)
                    strategy_cfg = apply_overlay(strategy_cfg, overlay)

        combos.append((axis_dict, strategy_cfg))

    return combos
