"""YAML configuration loading and merging for Serenity."""

from __future__ import annotations

from pathlib import Path

import yaml

from serenity.config.models import (
    BacktestConfig,
    DataProvidersConfig,
    RestrictedSymbolsConfig,
    RiskConfig,
    SerenityConfig,
    SettingsConfig,
    StrategyConfig,
    UniverseConfig,
)


def load_yaml(path: Path) -> dict:
    """Load a single YAML file and return its contents as a dict."""
    with open(path) as f:
        return yaml.safe_load(f) or {}


def load_config(config_dir: Path | str) -> SerenityConfig:
    """Load all configuration from the config directory.

    Reads settings.yaml, risk.yaml, backtest.yaml, data_providers.yaml,
    and all files in strategies/ and universes/ subdirectories.
    """
    config_dir = Path(config_dir)

    # Load individual configs
    settings = SettingsConfig(**load_yaml(config_dir / "settings.yaml"))
    risk = RiskConfig(**load_yaml(config_dir / "risk.yaml"))
    backtest = BacktestConfig(**load_yaml(config_dir / "backtest.yaml"))
    data_providers = DataProvidersConfig(**load_yaml(config_dir / "data_providers.yaml"))

    # Load all strategy configs (supports flat files and strategy subdirectories)
    strategies: dict[str, StrategyConfig] = {}
    strategies_dir = config_dir / "strategies"
    if strategies_dir.exists():
        for f in sorted(strategies_dir.glob("**/*.yaml")):
            data = load_yaml(f)
            strat = StrategyConfig(**data)
            strategies[strat.name] = strat

    # Load restricted symbols (compliance/legal exclusions)
    restricted = RestrictedSymbolsConfig()
    restricted_path = config_dir / "universes" / "restricted.yaml"
    if restricted_path.exists():
        restricted = RestrictedSymbolsConfig(**load_yaml(restricted_path))

    # Load all universe configs (skip restricted.yaml — handled above)
    universes: dict[str, UniverseConfig] = {}
    universes_dir = config_dir / "universes"
    if universes_dir.exists():
        for f in sorted(universes_dir.glob("*.yaml")):
            if f.name == "restricted.yaml":
                continue
            data = load_yaml(f)
            uni = UniverseConfig(**data)
            universes[uni.name] = uni

    return SerenityConfig(
        settings=settings,
        risk=risk,
        strategies=strategies,
        universes=universes,
        backtest=backtest,
        data_providers=data_providers,
        restricted=restricted,
    )
