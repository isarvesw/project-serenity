"""Grid config loader and combo generator for parameter sweep experiments."""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Any

import yaml

from serenity.config.models import GridConfig, StrategyConfig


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
) -> list[tuple[dict[str, Any], StrategyConfig]]:
    """Generate all parameter combinations for a grid experiment.

    Returns a list of (axis_values_dict, StrategyConfig) tuples — one per combo.
    axis_values_dict maps axis key → value chosen for this combo (for reporting).
    """
    if not grid_config.axes:
        return [({}, base_strategy)]

    keys = list(grid_config.axes.keys())
    value_lists = [grid_config.axes[k] for k in keys]

    combos = []
    for combo_values in itertools.product(*value_lists):
        axis_dict = dict(zip(keys, combo_values))

        # Apply overrides to a fresh copy of the base config
        base_dict = base_strategy.model_dump()
        for dotted_key, val in axis_dict.items():
            _set_nested(base_dict, dotted_key, val)

        strategy_cfg = StrategyConfig(**base_dict)
        combos.append((axis_dict, strategy_cfg))

    return combos
