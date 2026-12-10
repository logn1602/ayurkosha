"""Shared test setup.

No test reads the real stores or asks Pinecone what they hold: every eval run
in the tests records the fake store description below (a test can change it
through the ``run_stores`` fixture). store_contents itself is tested on small
stores built in the tests (tests/test_store_contents.py).
"""

import copy

import pytest

from src.ingestion.bm25_store import BUILD_FLAGS

FAKE_STORES = {
    "bm25_chunks": 3,
    "sources": {"api_all_volume.pdf": 3},
    "text_flags": {flag: None for flag in BUILD_FLAGS},
    "evidence": {},
    "build_record": None,
    "pinecone": {"index": "test-index", "vectors": 3, "matches_bm25_chunk_count": True},
}


@pytest.fixture(autouse=True)
def run_stores(monkeypatch):
    """The store description eval runs record; mutate it to change what the next run sees."""
    from src.evaluation import run_eval

    stores = copy.deepcopy(FAKE_STORES)
    monkeypatch.setattr(run_eval, "describe_run_stores", lambda: copy.deepcopy(stores))
    return stores
