"""Tests for scripts/reembed_changed.py (all offline: fake Pinecone index and embedder).

Run: python -m pytest tests/test_reembed_changed.py
"""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from src.ingestion import bm25_store, embedder, parent_store, pinecone_store

_SPEC = importlib.util.spec_from_file_location(
    "reembed_changed", Path(__file__).resolve().parents[1] / "scripts" / "reembed_changed.py")
reembed = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(reembed)

AH = "Ashtanga Hridaya"


def _chunk(cid, text, header):
    return {"chunk_id": cid, "parent_id": cid.rsplit("_C", 1)[0], "text": text,
            "metadata": {"source": "ah.pdf", "page": 1, "text_name": AH, "context_header": header}}


OLD = [
    _chunk("ah_1_P0_C0", "Hemorrhoids are treated with ksara.", f"{AH} > Sutrasthana, Ch (30) > Guda arsas"),
    _chunk("ah_2_P0_C0", "Glossary: Apaci means scrofula.", f"{AH} > Sutrasthana, Ch (30) > Guda arsas"),
    _chunk("ah_3_P0_C0", "Daily regimen begins at dawn.", f"{AH} > Sutrasthana, Dinacarya Adhyaya (2)"),
]
LONE_QUOTE = _chunk("ss_9_P0_C0", '"', "Sushruta Samhita > Kalpasthana")


def _new_corpus():
    children = copy.deepcopy(OLD) + [copy.deepcopy(LONE_QUOTE)]
    children[1]["metadata"]["context_header"] = f"{AH} > Annexure VI"     # the header fix
    return {"children": children, "parents": []}


class FakeIndex:
    def __init__(self, chunks):
        self.meta = {c["chunk_id"]: dict(c["metadata"]) for c in chunks}
        self.upserted = []

    def fetch(self, ids):
        return {"vectors": {i: {"values": [0.5, 0.5], "metadata": self.meta[i]} for i in ids if i in self.meta}}

    def upsert(self, vectors):
        for v in vectors:
            self.meta[v["id"]] = v["metadata"]
            self.upserted.append(v["id"])


@pytest.fixture
def cache(tmp_path):
    bm25_store.save_bm25_index(bm25_store.build_bm25_index(OLD), tmp_path / "bm25_index.pkl")
    parent_store.save_parent_store(parent_store.build_parent_store([]), tmp_path / "parent_store.json")
    return tmp_path


@pytest.fixture
def services(monkeypatch):
    index = FakeIndex(OLD + [LONE_QUOTE])
    calls = []

    def embed(texts):
        calls.append(list(texts))
        return [[0.1, 0.2] for _ in texts]

    monkeypatch.setattr(pinecone_store, "ensure_index", lambda name=None: index)
    monkeypatch.setattr(embedder, "embed_documents", embed)
    return index, calls


def test_diff_finds_header_changes_and_sets_aside_tokenless_chunks():
    diff = reembed.diff_corpus(_new_corpus()["children"], OLD)
    assert [c["chunk_id"] for c in diff["changed"]] == ["ah_2_P0_C0"]
    assert [c["chunk_id"] for c in diff["unindexed"]] == ["ss_9_P0_C0"]
    assert diff["added"] == diff["removed"] == diff["text_changed"] == diff["metadata_only"] == []


def test_a_tokenless_chunk_with_a_header_item_is_indexed(monkeypatch):
    from config.settings import settings
    monkeypatch.setattr(settings, "bm25_header_item", True)
    quote = {**copy.deepcopy(LONE_QUOTE), "context_item": "Kaisora Guggulu"}   # BM25 indexes the item
    diff = reembed.diff_corpus(copy.deepcopy(OLD) + [quote], OLD + [quote])
    assert diff["unindexed"] == [] and diff["added"] == []


def test_diff_reports_chunking_changes():
    children = copy.deepcopy(OLD[:2]) + [_chunk("ah_4_P0_C0", "A new chunk of text.", AH)]
    children[0]["text"] = "Different text."
    diff = reembed.diff_corpus(children, OLD)
    assert diff["text_changed"] == ["ah_1_P0_C0"]
    assert diff["added"] == ["ah_4_P0_C0"] and diff["removed"] == ["ah_3_P0_C0"]
    assert reembed.structural_problems(diff)


def test_plan_counts_calls_for_changed_chunks_only():
    diff = reembed.diff_corpus(_new_corpus()["children"], OLD)
    estimate = reembed.plan(diff)
    assert estimate["chunks"] == 1 and estimate["embed_calls"] == 1 and estimate["embed_calls_max"] == 1


def test_run_reembeds_only_changed_chunks_and_promotes_stores(cache, services):
    index, calls = services
    assert reembed.run(_new_corpus(), cache=cache) == 0
    assert calls == [[f"{AH} > Annexure VI\nGlossary: Apaci means scrofula."]]
    assert index.upserted == ["ah_2_P0_C0"]
    assert index.meta["ah_2_P0_C0"]["context_header"] == f"{AH} > Annexure VI"
    live = {c["chunk_id"]: c for c in bm25_store.load_bm25_index(cache / "bm25_index.pkl").chunks}
    assert live["ah_2_P0_C0"]["metadata"]["context_header"] == f"{AH} > Annexure VI"
    (backup,) = cache.glob("backup_*")
    assert sorted(p.name for p in backup.iterdir()) == ["bm25_index.pkl", "parent_store.json",
                                                        "previous_vectors.jsonl"]
    saved = [json.loads(line) for line in (backup / "previous_vectors.jsonl").read_text().splitlines()]
    assert saved == [{"id": "ah_2_P0_C0", "values": [0.5, 0.5], "metadata": OLD[1]["metadata"]}]


def test_run_resumes_without_reembedding_updated_chunks(cache, services):
    index, calls = services
    index.meta["ah_2_P0_C0"]["context_header"] = f"{AH} > Annexure VI"   # a stopped run got this far
    assert reembed.run(_new_corpus(), cache=cache) == 0
    assert calls == [] and index.upserted == []


def test_run_reembeds_a_tokenless_chunk_whose_header_changed(cache, services):
    index, calls = services
    corpus = _new_corpus()
    corpus["children"][-1]["metadata"]["context_header"] = "Sushruta Samhita > Uttaratantra"
    assert reembed.run(corpus, cache=cache) == 0
    assert sorted(index.upserted) == ["ah_2_P0_C0", "ss_9_P0_C0"]
    assert len(calls) == 1                     # both fit one batch


def test_run_refuses_when_chunking_changed(cache, services):
    index, calls = services
    corpus = _new_corpus()
    corpus["children"][0]["text"] = "Different text."
    assert reembed.run(corpus, cache=cache) == 1
    assert calls == [] and index.upserted == []
    assert not (cache / "staging").exists()


def test_run_stops_cleanly_on_quota(cache, services, monkeypatch):
    index, _ = services

    def quota(texts):
        raise embedder.CohereQuotaExhausted("trial quota used up")

    monkeypatch.setattr(embedder, "embed_documents", quota)
    assert reembed.run(_new_corpus(), cache=cache) == 2
    (backup,) = cache.glob("backup_*")
    assert [p.name for p in backup.iterdir()] == ["previous_vectors.jsonl"]    # stores not promoted
    live = bm25_store.load_bm25_index(cache / "bm25_index.pkl").chunks
    assert live[1]["metadata"]["context_header"] == OLD[1]["metadata"]["context_header"]
