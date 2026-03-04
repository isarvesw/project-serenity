"""YAML configuration loading and merging for Serenity."""

from __future__ import annotations

from pathlib import Path

import yaml

from serenity.config.models import (
    BacktestConfig,
    DataProvidersConfig,
    EthicalDenylistConfig,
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

    # Load all strategy configs from the strategies package.
    # Each strategy lives in src/serenity/domain/strategies/<strategy>/ alongside its code.
    strategies: dict[str, StrategyConfig] = {}
    strategies_pkg = Path(__file__).parent.parent / "domain" / "strategies"
    for f in sorted(strategies_pkg.glob("**/*.yaml")):
        data = load_yaml(f)
        if "name" not in data:
            continue  # skip non-strategy YAMLs (overlays, grids, etc.)
        strat = StrategyConfig(**data)
        strategies[strat.name] = strat

    # Load restricted symbols (compliance/legal exclusions)
    restricted = RestrictedSymbolsConfig()
    restricted_path = config_dir / "universes" / "restricted.yaml"
    if restricted_path.exists():
        restricted = RestrictedSymbolsConfig(**load_yaml(restricted_path))

    # Load ethical deny list (ESG/values-based exclusions)
    ethical_denylist = EthicalDenylistConfig()
    ethical_path = config_dir / "universes" / "ethical_denylist.yaml"
    if ethical_path.exists():
        ethical_denylist = EthicalDenylistConfig(**load_yaml(ethical_path))

    # Load discontinued symbols, grouped by source list (e.g. sp500, nasdaq100)
    discontinued: dict[str, set[str]] = {}
    discontinued_path = config_dir / "universes" / "discontinued.yaml"
    if discontinued_path.exists():
        raw = load_yaml(discontinued_path)
        for source_list, symbols in raw.items():
            discontinued[source_list] = set(symbols or [])

    # Load all universe configs (skip special files handled above)
    _skip = {"restricted.yaml", "discontinued.yaml", "ethical_denylist.yaml"}
    universes: dict[str, UniverseConfig] = {}
    universes_dir = config_dir / "universes"
    if universes_dir.exists():
        for f in sorted(universes_dir.glob("*.yaml")):
            if f.name in _skip:
                continue
            data = load_yaml(f)
            # Merge discontinued symbols for this universe's source list
            source_list = (data.get("source") or {}).get("base_list", "")
            if source_list and source_list in discontinued:
                existing = set(data.get("denylist") or [])
                data["denylist"] = list(existing | discontinued[source_list])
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
        ethical_denylist=ethical_denylist,
    )
