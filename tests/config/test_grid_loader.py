"""Tests for grid config loader and combo generator."""

from __future__ import annotations

import pytest

from serenity.config.grid_loader import generate_combos, load_grid_config
from serenity.config.models import GridConfig, StrategyConfig


def _make_strategy(**kwargs) -> StrategyConfig:
    defaults = {
        "name": "test_strategy",
        "parameters": {"ma_period": 100, "use_adx_filter": False},
        "stop_rules": {"method": "pullback_low"},
        "exit_rules": {"primary_target_r": 2.5},
    }
    defaults.update(kwargs)
    return StrategyConfig(**defaults)


class TestGridConfig:
    def test_combo_count_empty_axes(self):
        grid = GridConfig(base_strategy="test", axes={})
        assert grid.combo_count == 1

    def test_combo_count_single_axis(self):
        grid = GridConfig(base_strategy="test", axes={"parameters.x": [1, 2, 3]})
        assert grid.combo_count == 3

    def test_combo_count_multiple_axes(self):
        grid = GridConfig(
            base_strategy="test",
            axes={
                "parameters.a": [1, 2, 3],
                "parameters.b": [True, False],
            },
        )
        assert grid.combo_count == 6


class TestGenerateCombos:
    def test_empty_axes_returns_base(self):
        base = _make_strategy()
        grid = GridConfig(base_strategy="test", axes={})
        combos = generate_combos(grid, base)
        assert len(combos) == 1
        axis_dict, cfg = combos[0]
        assert axis_dict == {}
        assert cfg.parameters["ma_period"] == 100

    def test_single_axis_generates_correct_count(self):
        base = _make_strategy()
        grid = GridConfig(
            base_strategy="test",
            axes={"parameters.ma_period": [75, 100, 125]},
        )
        combos = generate_combos(grid, base)
        assert len(combos) == 3

    def test_cross_product(self):
        base = _make_strategy()
        grid = GridConfig(
            base_strategy="test",
            axes={
                "parameters.ma_period": [75, 100],
                "stop_rules.method": ["pullback_low", "atr_multiple"],
            },
        )
        combos = generate_combos(grid, base)
        assert len(combos) == 4

    def test_overrides_applied_correctly(self):
        base = _make_strategy()
        grid = GridConfig(
            base_strategy="test",
            axes={"parameters.ma_period": [75, 125]},
        )
        combos = generate_combos(grid, base)
        values = [cfg.parameters["ma_period"] for _, cfg in combos]
        assert values == [75, 125]

    def test_nested_override_stop_method(self):
        base = _make_strategy()
        grid = GridConfig(
            base_strategy="test",
            axes={"stop_rules.method": ["pullback_low", "atr_multiple"]},
        )
        combos = generate_combos(grid, base)
        methods = [cfg.stop_rules.method for _, cfg in combos]
        assert methods == ["pullback_low", "atr_multiple"]

    def test_base_not_mutated(self):
        base = _make_strategy()
        original_ma = base.parameters["ma_period"]
        grid = GridConfig(
            base_strategy="test",
            axes={"parameters.ma_period": [999]},
        )
        generate_combos(grid, base)
        assert base.parameters["ma_period"] == original_ma

    def test_axis_dict_matches_values(self):
        base = _make_strategy()
        grid = GridConfig(
            base_strategy="test",
            axes={
                "parameters.ma_period": [75, 100],
                "stop_rules.method": ["atr_multiple"],
            },
        )
        combos = generate_combos(grid, base)
        for axis_dict, cfg in combos:
            assert cfg.parameters["ma_period"] == axis_dict["parameters.ma_period"]
            assert cfg.stop_rules.method == axis_dict["stop_rules.method"]


class TestLoadGridConfig:
    def test_loads_flatgrid_yaml(self):
        grid = load_grid_config("config/strategies/pullback/pullback_flatgrid.yaml")
        assert grid.base_strategy == "pullback_m001"
        assert grid.combo_count == 144
        assert "parameters.ma_period" in grid.axes
        assert [75, 100, 125] == grid.axes["parameters.ma_period"]
