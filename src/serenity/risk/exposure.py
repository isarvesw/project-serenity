"""Portfolio heat and cluster exposure tracking.

Tracks open positions and computes aggregate exposure metrics
used by the risk engine to enforce heat caps and cluster limits.

See: thesis/04_RISK_MANAGEMENT.md
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from serenity.core.enums import Direction
from serenity.core.models import Position


@dataclass
class ExposureState:
    """Snapshot of current portfolio exposure."""

    total_heat_r: float = 0.0
    positions_by_strategy: dict[str, int] = field(default_factory=dict)
    positions_by_direction: dict[str, int] = field(default_factory=dict)
    positions_by_sector: dict[str, int] = field(default_factory=dict)


class ExposureTracker:
    """Tracks portfolio exposure for cluster limit enforcement.

    Maintains a list of open positions and computes heat (sum of
    outstanding R-risk) plus cluster counts by strategy, direction,
    and sector.
    """

    def __init__(self) -> None:
        self._positions: list[Position] = []

    @property
    def positions(self) -> list[Position]:
        """Return a copy of the tracked positions list."""
        return list(self._positions)

    def update(self, positions: list[Position]) -> None:
        """Replace the entire positions list.

        Args:
            positions: Full list of currently open positions.
        """
        self._positions = list(positions)

    def add_position(self, position: Position) -> None:
        """Add a single position to the tracker.

        Args:
            position: The position to add.
        """
        self._positions.append(position)

    def remove_position(self, position_id: str) -> None:
        """Remove a position by its ID.

        Args:
            position_id: The unique identifier of the position to remove.
        """
        self._positions = [
            p for p in self._positions if p.position_id != position_id
        ]

    def get_state(self, equity: float) -> ExposureState:
        """Compute current exposure state.

        Heat is expressed in R-units: sum(risk_amount) / (equity * r_percent).
        Since risk_amount already represents the dollar risk for each position,
        we normalize by equity and multiply by 100 to get a percentage-based
        R-unit count.  Example: if equity=10000, r_percent=0.01, one position
        with risk_amount=100 represents 1R of heat.  We compute:
        total_heat_r = sum(risk_amount) / equity * 100.

        This means total_heat_r is denominated such that 1.0 = 1R of heat
        when r_percent = 1%.

        Args:
            equity: Current account equity (used to normalize heat).

        Returns:
            ExposureState with computed metrics.
        """
        strategy_counts: dict[str, int] = defaultdict(int)
        direction_counts: dict[str, int] = defaultdict(int)
        sector_counts: dict[str, int] = defaultdict(int)
        total_risk = 0.0

        for pos in self._positions:
            total_risk += pos.risk_amount
            strategy_counts[pos.strategy] += 1
            direction_counts[pos.direction.value] += 1

            # Sector is optional metadata; fall back to "UNKNOWN".
            sector = pos.symbol  # placeholder -- real sector lookup later
            if hasattr(pos, "metadata") and isinstance(
                getattr(pos, "metadata", None), dict
            ):
                sector = pos.metadata.get("sector", "UNKNOWN")  # type: ignore[union-attr]
            else:
                sector = "UNKNOWN"
            sector_counts[sector] += 1

        # Normalize heat to R-units (see docstring).
        total_heat_r = (total_risk / equity * 100) if equity > 0 else 0.0

        return ExposureState(
            total_heat_r=total_heat_r,
            positions_by_strategy=dict(strategy_counts),
            positions_by_direction=dict(direction_counts),
            positions_by_sector=dict(sector_counts),
        )
