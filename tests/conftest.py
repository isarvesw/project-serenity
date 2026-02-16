"""Shared test fixtures for Serenity test suite."""

import pytest
from pathlib import Path


@pytest.fixture
def project_root() -> Path:
    """Return the project root directory."""
    return Path(__file__).parent.parent


@pytest.fixture
def config_dir(project_root: Path) -> Path:
    """Return the config directory."""
    return project_root / "config"


@pytest.fixture
def tmp_data_dir(tmp_path: Path) -> Path:
    """Create and return a temporary data directory structure."""
    (tmp_path / "raw").mkdir()
    (tmp_path / "clean" / "daily").mkdir(parents=True)
    (tmp_path / "universe").mkdir()
    return tmp_path
