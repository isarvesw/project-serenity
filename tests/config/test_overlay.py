"""Tests for overlay deep-merge logic."""

from __future__ import annotations

import pytest

from serenity.config.models import StrategyConfig
from serenity.config.overlay import apply_overlay, apply_overlays, deep_merge, load_overlay


def _make_strategy(**kwargs) -> StrategyConfig:
    defaults = {
        "name": "test",
        "parameters": {"ma_period": 100},
        "stop_rules": {"method": "pullback_low"},
        "exit_rules": {"primary_target_r": 2.5, "use_trailing_stop": True},
    }
    defaults.update(kwargs)
    return StrategyConfig(**defaults)


class TestDeepMerge:
    def test_flat_override(self):
        result = deep_merge({"a": 1, "b": 2}, {"b": 99})
        assert result == {"a": 1, "b": 99}

    def test_nested_merge(self):
        base = {"stop": {"method": "pullback", "buffer": 0.2}}
        patch = {"stop": {"method": "atr"}}
        result = deep_merge(base, patch)
        assert result["stop"]["method"] == "atr"
        assert result["stop"]["buffer"] == 0.2  # preserved

    def test_base_not_mutated(self):
        base = {"a": {"x": 1}}
        deep_merge(base, {"a": {"y": 2}})
        assert "y" not in base["a"]

    def test_new_key_added(self):
        result = deep_merge({"a": 1}, {"b": 2})
        assert result["b"] == 2

    def test_non_dict_value_overrides_dict(self):
        result = deep_merge({"a": {"x": 1}}, {"a": "scalar"})
        assert result["a"] == "scalar"


class TestApplyOverlay:
    def test_stop_method_patched(self):
        strategy = _make_strategy()
        overlay = {"stop_rules": {"method": "atr_multiple", "atr_multiple": 1.5}}
        patched = apply_overlay(strategy, overlay)
        assert patched.stop_rules.method == "atr_multiple"
        assert patched.stop_rules.atr_multiple == 1.5

    def test_exit_rules_patched(self):
        strategy = _make_strategy()
        overlay = {"exit_rules": {"primary_target_r": 3.0, "use_trailing_stop": False}}
        patched = apply_overlay(strategy, overlay)
        assert patched.exit_rules.primary_target_r == 3.0
        assert patched.exit_rules.use_trailing_stop is False

    def test_original_not_mutated(self):
        strategy = _make_strategy()
        apply_overlay(strategy, {"exit_rules": {"primary_target_r": 9.9}})
        assert strategy.exit_rules.primary_target_r == 2.5


class TestApplyOverlays:
    def test_multiple_overlays_applied_in_order(self):
        strategy = _make_strategy()
        o1 = {"stop_rules": {"method": "atr_multiple"}}
        o2 = {"exit_rules": {"primary_target_r": 3.0}}
        patched = apply_overlays(strategy, [o1, o2])
        assert patched.stop_rules.method == "atr_multiple"
        assert patched.exit_rules.primary_target_r == 3.0

    def test_later_overlay_wins(self):
        strategy = _make_strategy()
        o1 = {"stop_rules": {"method": "first"}}
        o2 = {"stop_rules": {"method": "second"}}
        patched = apply_overlays(strategy, [o1, o2])
        assert patched.stop_rules.method == "second"

    def test_empty_list_returns_unchanged(self):
        strategy = _make_strategy()
        patched = apply_overlays(strategy, [])
        assert patched.stop_rules.method == strategy.stop_rules.method


class TestLoadOverlay:
    def test_load_atr_stop(self):
        overlay = load_overlay("stops/atr_stop", "config")
        assert "stop_rules" in overlay
        assert overlay["stop_rules"]["method"] == "atr_multiple"

    def test_load_strips_description(self):
        overlay = load_overlay("stops/atr_stop", "config")
        assert "description" not in overlay

    def test_load_trailing_exit(self):
        overlay = load_overlay("exits/trailing_2atr", "config")
        assert overlay["exit_rules"]["use_trailing_stop"] is True

    def test_missing_overlay_raises(self):
        with pytest.raises(FileNotFoundError):
            load_overlay("stops/nonexistent", "config")
