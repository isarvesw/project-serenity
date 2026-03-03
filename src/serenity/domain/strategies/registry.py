"""Strategy registry -- discovers, stores, and retrieves strategy instances."""
from __future__ import annotations

from serenity.config.models import StrategyConfig
from serenity.domain.strategies.base import Strategy


class StrategyRegistry:
    """Central registry for all available strategy instances.

    Strategies must be explicitly registered via ``register()``.  The registry
    enforces unique names -- registering a second strategy with the same name
    will raise a ``ValueError``.
    """

    def __init__(self) -> None:
        self._strategies: dict[str, Strategy] = {}

    def register(self, strategy: Strategy) -> None:
        """Register a strategy instance.

        Raises
        ------
        ValueError
            If a strategy with the same name is already registered.
        """
        name = strategy.name()
        if name in self._strategies:
            raise ValueError(
                f"Strategy '{name}' is already registered. "
                "Each strategy name must be unique."
            )
        self._strategies[name] = strategy

    def get(self, name: str) -> Strategy:
        """Return the strategy registered under *name*.

        Raises
        ------
        KeyError
            If no strategy with that name exists.
        """
        if name not in self._strategies:
            raise KeyError(
                f"Strategy '{name}' not found. "
                f"Available: {list(self._strategies.keys())}"
            )
        return self._strategies[name]

    def list_strategies(self) -> list[str]:
        """Return sorted list of all registered strategy names."""
        return sorted(self._strategies.keys())

    def get_enabled(self, config: dict[str, StrategyConfig]) -> list[Strategy]:
        """Return registered strategies that are enabled in the given config.

        Parameters
        ----------
        config:
            Mapping of strategy name -> StrategyConfig.  Only strategies whose
            ``enabled`` flag is ``True`` **and** that are present in the
            registry will be returned.

        Returns
        -------
        list[Strategy]
            Enabled strategies, in alphabetical order by name.
        """
        enabled: list[Strategy] = []
        for name in sorted(config.keys()):
            strategy_cfg = config[name]
            if strategy_cfg.enabled and name in self._strategies:
                enabled.append(self._strategies[name])
        return enabled
