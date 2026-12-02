"""Shared fixtures: one seeded database and one retrieval index per session."""
from __future__ import annotations

import pytest

from scripts.seed import seed


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("trustchain") / "seed.db"
    seed(path)
    return path


@pytest.fixture(scope="session")
def rag_index():
    from app.ai.rag import RetrievalIndex

    index = RetrievalIndex(qdrant_path=":memory:")
    index.build()
    try:
        yield index
    finally:
        index.close()
