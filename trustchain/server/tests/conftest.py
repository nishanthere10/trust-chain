"""Shared fixtures: one seeded database and one retrieval index per session."""
from __future__ import annotations

import os

import pytest

from scripts.seed import seed

DEFAULT_TEST_HMAC_KEY = "0123456789abcdef" * 4


@pytest.fixture(scope="session", autouse=True)
def default_test_hmac_key():
    """Ensure clean-shell pytest runs have a deterministic hex HMAC test key."""
    previous = os.environ.get("TRUSTCHAIN_HMAC_KEY")
    if not previous:
        os.environ["TRUSTCHAIN_HMAC_KEY"] = DEFAULT_TEST_HMAC_KEY
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("TRUSTCHAIN_HMAC_KEY", None)
        else:
            os.environ["TRUSTCHAIN_HMAC_KEY"] = previous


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
