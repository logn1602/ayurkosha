"""Tests for src/evaluation/store_contents.py: detecting how a store was built from its data.

Small BM25 stores are built here under chosen settings, so each test knows the
truth the detection must recover. Offline; the real data/cache is never read.

Run: python -m pytest tests/test_store_contents.py
"""

import pytest

from config.settings import settings
from src.evaluation import store_contents as sc
from src.ingestion import bm25_store
from src.ingestion.bm25_store import BUILD_FLAGS, build_bm25_index


def _chunk(cid, source, text, header=None, bm25_text=None):
    meta = {"source": source, "page": 1}
    if header:
        meta["context_header"] = header
    out = {"chunk_id": cid, "parent_id": f"{cid}_P", "text": text, "metadata": meta}
    if bm25_text:
        out["bm25_text"] = bm25_text
    return out


OLD_API = ["Vip¡ka of A¿vagandh¡ is Madhura and Gu¸a is Guru.", "V¢rya of Bal¡ is á¢ta; Rasa is Madhura."]
NEW_API = ["Vipāka of Aśvagandhā is Madhura and Guṇa is Guru.", "Vīrya of Balā is Śīta; Rasa is Madhura."]
SUSHRUTA = ["The treatment of Āmavāta begins with Langhana and Svedana.",
            "Pāṇḍu is treated with Lauha preparations and Triphalā."]


def _build(monkeypatch, children, **flags):
    for flag in BUILD_FLAGS:
        monkeypatch.setattr(settings, flag, flags.get(flag, False))
    return build_bm25_index(children)


def _old_build(monkeypatch):
    children = ([_chunk(f"api_{i}", "api_all_volume.pdf", t) for i, t in enumerate(OLD_API)]
                + [_chunk(f"ss_{i}", "sushruta_samhita_vol_1.pdf", t) for i, t in enumerate(SUSHRUTA)]
                + [_chunk("ch_0", "charaka_samhita_pv_sharma.pdf", "वातव्याधि चिकित्सा")])
    return _build(monkeypatch, children)


def _new_build(monkeypatch, split=False):
    children = ([_chunk(f"api_{i}", "api_all_volume.pdf", t, header="API > Monograph") for i, t in enumerate(NEW_API)]
                + [_chunk(f"ss_{i}", "sushruta_samhita_vol_1.pdf", t, header="Sushruta > Chikitsa",
                          bm25_text=("the treat ment of amavata" if split else None))
                   for i, t in enumerate(SUSHRUTA)])
    flags = dict(apply_font_char_map=True, bm25_fold_diacritics=True, split_glued_ocr_words=split,
                 contextual_chunk_headers=True, bm25_header_item=True, exclude_charaka=True,
                 exclude_ah_srikantha_murthy=True, exclude_ah_sanskrit_commentaries=True)
    return _build(monkeypatch, children, **flags)


def test_an_old_build_is_recognized_whatever_the_settings_say(monkeypatch):
    index = _old_build(monkeypatch)
    index.build_info = None                                 # pickled before build records existed
    for flag in BUILD_FLAGS:                                # settings now describe the new build
        monkeypatch.setattr(settings, flag, True)
    stores = sc.describe_stores(index)
    assert stores["text_flags"] == {
        "apply_font_char_map": False, "bm25_fold_diacritics": False, "split_glued_ocr_words": False,
        "contextual_chunk_headers": False, "bm25_header_item": None, "exclude_charaka": False,
        "exclude_ah_srikantha_murthy": True, "exclude_ah_sanskrit_commentaries": True}
    ev = stores["evidence"]
    assert ev["exclude_charaka"] == "in the store: charaka_samhita_pv_sharma.pdf (1 chunks)"
    assert ev["apply_font_char_map"].startswith("2 of 2 Pharmacopoeia chunks hold legacy-font characters")
    assert ev["contextual_chunk_headers"] == "0 of 5 chunks carry a context header"
    assert "5/5 sampled chunks equal their raw text tokenized with folding off" in ev["bm25_fold_diacritics"]
    assert stores["sources"]["charaka_samhita_pv_sharma.pdf"] == 1 and stores["build_record"] is None
    assert settings.bm25_fold_diacritics is True            # the probe put the setting back


def test_a_new_build_is_recognized(monkeypatch):
    stores = sc.describe_stores(_new_build(monkeypatch))
    assert stores["text_flags"] == {flag: True for flag in BUILD_FLAGS} | {"split_glued_ocr_words": False}
    assert "0/4 sampled chunks equal their raw text tokenized with folding off, 4/4 with folding on" \
        in stores["evidence"]["bm25_fold_diacritics"]
    assert stores["build_record"]["bm25_fold_diacritics"] is True


def test_what_the_content_cannot_settle_comes_from_the_build_record(monkeypatch):
    stores = sc.describe_stores(_new_build(monkeypatch, split=True))
    assert stores["text_flags"]["bm25_fold_diacritics"] is True              # folded API chunks still match
    assert stores["text_flags"]["split_glued_ocr_words"] is True              # only the build record knows
    assert "taken from the store's build record" in stores["evidence"]["split_glued_ocr_words"]


def test_without_a_build_record_an_unsettled_flag_stays_unknown(monkeypatch):
    index = _new_build(monkeypatch, split=True)
    index.build_info = None
    stores = sc.describe_stores(index)
    assert stores["text_flags"]["split_glued_ocr_words"] is None
    assert "not detectable" in stores["evidence"]["split_glued_ocr_words"]


def test_text_that_folding_leaves_alone_cannot_tell_folding(monkeypatch):
    children = [_chunk(f"afi_{i}", "afi_part1.pdf", f"Take dose {i} with warm water after food")
                for i in range(3)]
    index = _build(monkeypatch, children)
    index.build_info = None
    flags = sc.describe_stores(index)["text_flags"]
    assert flags["bm25_fold_diacritics"] is None and flags["split_glued_ocr_words"] is False
    assert flags["apply_font_char_map"] is None                              # no Pharmacopoeia chunks


def test_header_items_come_from_the_build_record(monkeypatch):
    index = _new_build(monkeypatch)
    assert sc.describe_stores(index)["text_flags"]["bm25_header_item"] is True
    index.build_info = {k: v for k, v in index.build_info.items() if k != "bm25_header_item"}
    stores = sc.describe_stores(index)                       # built before the flag existed
    assert stores["text_flags"]["bm25_header_item"] is None
    assert "build record predates this flag" in stores["evidence"]["bm25_header_item"]


def test_the_build_record_disagreeing_with_the_content_is_noted(monkeypatch):
    index = _old_build(monkeypatch)
    index.build_info = {**index.build_info, "contextual_chunk_headers": True}
    stores = sc.describe_stores(index)
    assert stores["text_flags"]["contextual_chunk_headers"] is False         # the content wins
    assert "the build record says True" in stores["evidence"]["contextual_chunk_headers"]


def test_an_index_without_tokens_leaves_folding_unknown(monkeypatch):
    index = bm25_store.BM25Index(bm25=None, chunks=_old_build(monkeypatch).chunks)
    flags = sc.describe_stores(index)["text_flags"]
    assert flags["bm25_fold_diacritics"] is None and flags["split_glued_ocr_words"] is None


@pytest.mark.parametrize("vectors, matches", [(5, True), (46827, False), (None, None)])
def test_pinecone_count_ties_the_index_to_the_store(monkeypatch, vectors, matches):
    stores = sc.describe_stores(_old_build(monkeypatch), pinecone_vectors=vectors)
    assert stores["pinecone"]["matches_bm25_chunk_count"] is matches
    assert any("different builds" in m for m in sc.query_mismatches(stores, sc.query_settings())) == (matches is False)


def test_query_mismatches(monkeypatch):
    old = sc.describe_stores(_old_build(monkeypatch))
    assert sc.query_mismatches(old, {"bm25_fold_diacritics": False, "contextual_chunk_headers": False}) == []
    (fold,) = sc.query_mismatches(old, {"bm25_fold_diacritics": True, "contextual_chunk_headers": True})
    assert "bm25_fold_diacritics=True" in fold and "built with False" in fold
    new = sc.describe_stores(_new_build(monkeypatch))
    (headers,) = sc.query_mismatches(new, {"bm25_fold_diacritics": True, "contextual_chunk_headers": False})
    assert "rerank sees raw text" in headers


def test_summary_line(monkeypatch):
    line = sc.summary_line(sc.describe_stores(_old_build(monkeypatch)))
    assert line == ("5 BM25 chunks; excluded volumes present: charaka; headers off, font map off, "
                    "folding off, glued-word split off, header items in BM25 off")
    assert sc.summary_line(sc.describe_stores(_new_build(monkeypatch))).endswith("header items in BM25 on")


def test_new_indexes_carry_a_build_record_and_old_pickles_read_as_none(monkeypatch):
    index = _new_build(monkeypatch)
    assert set(index.build_info) == {"built_at", *BUILD_FLAGS}
    old = bm25_store.BM25Index.__new__(bm25_store.BM25Index)       # as unpickled from before the attribute
    old.__dict__.update({"_bm25": None, "chunks": []})
    assert getattr(old, "build_info", None) is None
