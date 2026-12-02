"""Shared fixtures: one seeded database for the whole test session."""
from __future__ import annotations

import pytest

from scripts.seed import seed


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("trustchain") / "seed.db"
    seed(path)
    return path
