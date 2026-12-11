"""Tests for scripts/rebuild_bm25.py (offline; temporary cache folder).

Run: python -m pytest tests/test_rebuild_bm25.py
"""

import copy
import importlib.util
from pathlib import Path

import pytest

from config.settings import settings
from src.ingestion import bm25_store

_SPEC = importlib.util.spec_from_file_location(
    "rebuild_bm25", Path(__file__).resolve().parents[1] / "scripts" / "rebuild_bm25.py")
rebuild = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rebuild)

API = "Ayurvedic Pharmacopoeia of India"


def _chunk(cid, text, header, item=None):
    out = {"chunk_id": cid, "parent_id": cid.rsplit("_C", 1)[0], "text": text,
           "metadata": {"source": "api.pdf", "page": 1, "text_name": API, "context_header": header}}
    if item:
        out["context_item"] = item
    return out


CHILDREN = [
    _chunk("api_1_P0_C0", "Rasa : Tikta, Kasaya. Guna : Laghu.", f"{API} > Properties and Action > Asvagandha (Rt.)",
           "Asvagandha (Rt.)"),
    _chunk("api_2_P0_C0", "Consists of dried roots of the plant.", f"{API} > Atibala (Rt.)", "Atibala (Rt.)"),
    _chunk("api_3_P0_C0", "General notices on weights and measures.", API),
]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "bm25_header_item", False)            # the live index predates items
    bm25_store.save_bm25_index(bm25_store.build_bm25_index(CHILDREN), tmp_path / "bm25_index.pkl")
    monkeypatch.setattr(settings, "bm25_header_item", True)
    return tmp_path


def test_items_change_tokens_only_and_the_live_index_is_backed_up(cache):
    before = (cache / "bm25_index.pkl").read_bytes()
    assert rebuild.run({"children": copy.deepcopy(CHILDREN), "parents": []}, cache) == 0
    backups = list(cache.glob("backup_*"))
    assert len(backups) == 1 and (backups[0] / "bm25_index.pkl").read_bytes() == before
    live = bm25_store.load_bm25_index(cache / "bm25_index.pkl")
    assert live.build_info["bm25_header_item"] is True
    assert [h["chunk_id"] for h in live.search("Ashwagandha", top_n=3)][0] == "api_1_P0_C0"


def test_compare_counts_token_changes_per_work(cache):
    live = bm25_store.load_bm25_index(cache / "bm25_index.pkl")
    diff = rebuild.compare(bm25_store.build_bm25_index(CHILDREN), live)
    assert diff["tokens_changed"] == ["api_1_P0_C0", "api_2_P0_C0"]       # the chunk with no item keeps its tokens
    assert diff["tokens_changed_by_work"] == {API: 2}
    assert rebuild.problems(diff) == []


@pytest.mark.parametrize("change", ["header", "text", "added", "removed"])
def test_refuses_when_the_chunks_themselves_changed(cache, change, capsys):
    children = copy.deepcopy(CHILDREN)
    if change == "header":
        children[1]["metadata"]["context_header"] = f"{API} > Synonyms > Atibala (Rt.)"
    elif change == "text":
        children[2]["text"] = "General notices."
    elif change == "added":
        children.append(_chunk("api_4_P0_C0", "A new chunk.", API))
    else:
        children.pop()
    before = (cache / "bm25_index.pkl").read_bytes()
    assert rebuild.run({"children": children, "parents": []}, cache) == 1
    assert "Refusing" in capsys.readouterr().err
    assert (cache / "bm25_index.pkl").read_bytes() == before and not list(cache.glob("backup_*"))
