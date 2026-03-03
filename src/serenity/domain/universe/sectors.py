"""Sector mapping utilities for universe and risk management."""

from __future__ import annotations

import logging
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

_DEFAULT_PATH = Path("config/sectors/sp500_sectors.yaml")


def load_sector_map(path: Path | str | None = None) -> dict[str, str]:
    """Load symbol → GICS sector mapping from a YAML file.

    Falls back to an empty dict (sector = 'UNKNOWN') if the file doesn't
    exist — sector cluster limits simply won't apply until populated.

    Args:
        path: Path to the sector YAML. Defaults to config/sectors/sp500_sectors.yaml
              resolved relative to cwd (project root when running CLI tools).

    Returns:
        Dict mapping symbol string to GICS sector string.
    """
    resolved = Path(path) if path else _DEFAULT_PATH
    if not resolved.exists():
        logger.debug("Sector map not found at %s — sector limits inactive", resolved)
        return {}

    with open(resolved) as f:
        raw = yaml.safe_load(f) or {}

    # Filter out comment-only lines that yaml parses as None keys
    sector_map = {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}
    logger.info("Loaded sector map: %d symbols from %s", len(sector_map), resolved)
    return sector_map
