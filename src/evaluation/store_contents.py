"""
AyurKosha: what the stores actually contain
Works out, from the stores themselves rather than from settings, how the
indexed corpus was built, so an eval run header can label a run on an old
build as one even when the current settings describe a newer build:

  exclude_*                 which source files are in the BM25 store
  contextual_chunk_headers  whether chunks carry a context header
  apply_font_char_map       whether Pharmacopoeia chunks still hold the legacy
                            font's characters (the map replaces every one)
  bm25_fold_diacritics,     whether the stored BM25 tokens of sampled chunks
  split_glued_ocr_words     equal their raw text tokenized with folding off
                            (an unfolded, unsplit build) or on (folded,
                            unsplit)

What the content can't settle comes from the build record that newer stores
carry (bm25_store.build_record), or stays None ("not detectable"). The
Pinecone index is tied to the local store by vector count: the same build
has the same number of vectors as BM25 chunks.

The flags are checked against the settings queries run with
(``query_mismatches``): e.g. folded query tokens against an unfolded index.

Build this in: Phase 6
"""

from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import contextmanager
from typing import Any

from config.settings import settings
from src.ingestion.bm25_store import BUILD_FLAGS
from src.ingestion.metadata import EXCLUDE_FLAGS, exclusion_flag, infer_text_name

# The Pharmacopoeia's legacy-font characters for ā, ś, ṇ, ī: thousands of them
# before the font map, none after it (text_cleanup.API_CHAR_MAP).
API_LEGACY_CHARS = ("¡", "¿", "¸", "¢")
_API = "Ayurvedic Pharmacopoeia of India"
PROBE_PER_SOURCE = 20       # chunks per source file for the BM25 token probe
PROBE_MATCH = 0.95          # share of sampled chunks that must match exactly
# Index and stores agree when counts match within this share: mixing builds
# differs by thousands (old 46,827 vectors vs new 22,718 chunks), a stray vector by one.
COUNT_TOLERANCE = 0.005
# Settings that change how queries run (the rest only matter at ingestion).
QUERY_FLAGS = ("bm25_fold_diacritics", "contextual_chunk_headers")


@contextmanager
def _folding(on: bool):
    saved = settings.bm25_fold_diacritics
    settings.bm25_fold_diacritics = on
    try:
        yield
    finally:
        settings.bm25_fold_diacritics = saved


def token_probe(index) -> dict[str, int] | None:
    """How many sampled chunks' stored BM25 tokens equal their raw text tokenized
    with folding off / on. None if the index doesn't expose its tokens."""
    from src.retrieval.tokenizer import tokenize_ayurvedic

    doc_freqs = getattr(getattr(index, "_bm25", None), "doc_freqs", None)
    if doc_freqs is None or len(doc_freqs) != len(index.chunks):
        return None
    by_source: dict[str, list[int]] = defaultdict(list)
    for i, chunk in enumerate(index.chunks):
        by_source[(chunk.get("metadata") or {}).get("source") or ""].append(i)
    sample = [i for ids in by_source.values()
              for i in ids[::max(1, len(ids) // PROBE_PER_SOURCE)][:PROBE_PER_SOURCE]]
    result = {"sampled": len(sample)}
    for name, on in (("exact_fold_off", False), ("exact_fold_on", True)):
        with _folding(on):
            result[name] = sum(1 for i in sample
                               if set(doc_freqs[i]) == set(tokenize_ayurvedic(index.chunks[i].get("text", ""))))
    return result


def describe_stores(index, pinecone_vectors: int | None = None, pinecone_error: str | None = None) -> dict[str, Any]:
    """What a BM25 store (and the Pinecone index beside it) contain, detected from the data.

    Returns {"bm25_chunks", "sources", "text_flags", "evidence", "build_record", "pinecone"}:
    ``text_flags`` gives each build flag as True / False, or None when
    neither the content nor a build record settles it; ``evidence`` says how
    each was decided.
    """
    chunks = index.chunks
    sources = Counter((c.get("metadata") or {}).get("source") or "" for c in chunks)
    flags: dict[str, bool | None] = {}
    evidence: dict[str, str] = {}

    for flag in EXCLUDE_FLAGS:
        present = {s: n for s, n in sources.items() if exclusion_flag(s) == flag}
        flags[flag] = not present
        evidence[flag] = ("in the store: " + ", ".join(f"{s} ({n} chunks)" for s, n in sorted(present.items()))
                          if present else "no such source file in the store")

    with_header = sum(1 for c in chunks if (c.get("metadata") or {}).get("context_header"))
    flags["contextual_chunk_headers"] = with_header > 0
    evidence["contextual_chunk_headers"] = f"{with_header} of {len(chunks)} chunks carry a context header"
    flags["bm25_header_item"] = None        # payloads keep the header, not which part was indexed
    evidence["bm25_header_item"] = "the stored chunks don't show whether header items were indexed"

    api = [c.get("text", "") for c in chunks if infer_text_name((c.get("metadata") or {}).get("source") or "") == _API]
    legacy = sum(1 for text in api if any(ch in text for ch in API_LEGACY_CHARS))
    flags["apply_font_char_map"] = (legacy == 0) if api else None
    evidence["apply_font_char_map"] = (
        f"{legacy} of {len(api)} Pharmacopoeia chunks hold legacy-font characters ({' '.join(API_LEGACY_CHARS)})"
        if api else "no Pharmacopoeia chunks to check")

    probe = token_probe(index)
    fold = split = None
    if probe:
        n, off, on = probe["sampled"], probe["exact_fold_off"], probe["exact_fold_on"]
        off_ok, on_ok = off >= PROBE_MATCH * n, on >= PROBE_MATCH * n
        if off_ok or on_ok:
            split = False           # the tokens are the raw text's, so nothing was glue-split
        if off_ok != on_ok:
            fold = on_ok            # when both match, the text gives folding nothing to change
        elif not off_ok and on > off:
            fold = True             # folded, and something else (splitting) changed some chunks
        what = (f"stored BM25 tokens of {off}/{n} sampled chunks equal their raw text tokenized with folding "
                f"off, {on}/{n} with folding on")
    else:
        what = "the index doesn't expose its BM25 tokens"
    flags["bm25_fold_diacritics"], flags["split_glued_ocr_words"] = fold, split
    evidence["bm25_fold_diacritics"] = evidence["split_glued_ocr_words"] = what

    build = getattr(index, "build_info", None)
    for flag in BUILD_FLAGS:
        if build and flag in build:
            if flags[flag] is None:
                flags[flag] = build[flag]
                evidence[flag] += "; not settled by the content, so taken from the store's build record"
            elif flags[flag] != build[flag]:
                evidence[flag] += f"; the build record says {build[flag]}, the content says otherwise"
        elif flags[flag] is None:
            evidence[flag] += ("; not detectable (the store's build record predates this flag)" if build
                               else "; not detectable (the store has no build record)")

    matches = None
    if pinecone_vectors is not None:
        matches = abs(pinecone_vectors - len(chunks)) <= COUNT_TOLERANCE * max(len(chunks), 1)
    pinecone = {"index": settings.pinecone_index_name, "vectors": pinecone_vectors,
                "matches_bm25_chunk_count": matches}
    if pinecone_error:
        pinecone["error"] = pinecone_error
    return {
        "bm25_chunks": len(chunks),
        "sources": dict(sorted(sources.items())),
        "text_flags": {flag: flags[flag] for flag in BUILD_FLAGS},
        "evidence": {flag: evidence[flag] for flag in BUILD_FLAGS},
        "build_record": build,
        "pinecone": pinecone,
    }


def query_settings() -> dict[str, Any]:
    """The settings queries run with, as a run header records them."""
    from src.utils.transliterate import ENGLISH_TOP_N

    return {**{flag: getattr(settings, flag) for flag in QUERY_FLAGS}, "romanization_english_top_n": ENGLISH_TOP_N}


def query_mismatches(stores: dict[str, Any], query: dict[str, Any]) -> list[str]:
    """Where queries run differently from how the stores were built."""
    built = stores.get("text_flags") or {}
    out = []
    fold = built.get("bm25_fold_diacritics")
    if fold is not None and fold != query.get("bm25_fold_diacritics"):
        out.append(f"queries are tokenized with bm25_fold_diacritics={query.get('bm25_fold_diacritics')} but the "
                   f"BM25 index was built with {fold}, so keyword matching mixes two tokenizations")
    if built.get("contextual_chunk_headers") and not query.get("contextual_chunk_headers"):
        out.append("chunks carry context headers but contextual_chunk_headers=False, so rerank sees raw text "
                   "while the embeddings were built with headers")
    if (stores.get("pinecone") or {}).get("matches_bm25_chunk_count") is False:
        out.append(f"Pinecone index '{stores['pinecone']['index']}' has {stores['pinecone']['vectors']} vectors but "
                   f"the BM25 store has {stores['bm25_chunks']} chunks: the two are from different builds")
    return out


def stores_fingerprint(stores: dict[str, Any]) -> dict[str, Any]:
    """The parts of a store description that must stay put for a resumed run to stay comparable."""
    return {"bm25_chunks": stores.get("bm25_chunks"), "sources": stores.get("sources"),
            "text_flags": stores.get("text_flags"), "pinecone_vectors": (stores.get("pinecone") or {}).get("vectors")}


def summary_line(stores: dict[str, Any]) -> str:
    """One line for a console: chunk count, excluded volumes present, and the build flags."""
    f = stores["text_flags"]
    present = [flag.removeprefix("exclude_") for flag in EXCLUDE_FLAGS if f.get(flag) is False]
    def show(v):
        return "unknown" if v is None else ("on" if v else "off")
    return (f"{stores['bm25_chunks']} BM25 chunks; excluded volumes present: {', '.join(present) or 'none'}; "
            f"headers {show(f['contextual_chunk_headers'])}, font map {show(f['apply_font_char_map'])}, "
            f"folding {show(f['bm25_fold_diacritics'])}, glued-word split {show(f['split_glued_ocr_words'])}, "
            f"header items in BM25 {show(f.get('bm25_header_item'))}")
