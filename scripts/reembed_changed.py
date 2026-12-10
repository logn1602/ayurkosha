"""
AyurKosha: re-embed changed chunks in place
After a change to how chunks are headed (src/ingestion/context_headers.py),
only the chunks whose embedded text (``contextual_text``: header + text)
changed need new vectors. This builds the corpus with the current code,
compares every chunk with the one the live stores were built from (the live
BM25 store holds the same chunks, headers included, as the vectors in the
live Pinecone index), and re-embeds just the changed ones. Their vectors and
metadata are overwritten by id in the live index; nothing else is touched.

It refuses to run when the chunking itself changed (chunks added, removed
or with different text): that needs a full rebuild, scripts/reingest.py.
A chunk with no BM25 tokens (e.g. a lone quote mark) has a vector but is not
in the BM25 store, so --run compares its header with Pinecone's instead.

DEFAULT IS A DRY RUN: offline, no API calls, nothing written. It prints the
exact number of changed chunks, Cohere embed calls, tokens and time.

  python scripts/reembed_changed.py          # dry run (plan only)
  python scripts/reembed_changed.py --run    # execute

--run steps:
  1. build the corpus; write BM25 + parent stores to data/cache/staging/reembed/
  2. ask Pinecone which changed chunks (and chunks with no BM25 tokens)
     already carry their new header: a run stopped by the Cohere quota
     resumes where it stopped
  3. save the vectors and metadata those chunks have now to
     data/cache/backup_<timestamp>/previous_vectors.jsonl, so they can be put
     back with Pinecone upserts alone (no Cohere calls)
  4. embed the rest in batches of 96 and upsert them into the live index
  5. verify every changed chunk now carries its new header in Pinecone
  6. back up data/cache/{bm25_index.pkl,parent_store.json} to the same
     backup folder and promote the staged stores
"""

import argparse
import json
import logging
import math
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover
    pass

from config.settings import settings
from src.ingestion import bm25_store, parent_store
from src.ingestion.context_headers import contextual_text
from src.ingestion.embedder import MAX_BATCH, CohereQuotaExhausted
from src.ingestion.pipeline import PROJECT_ROOT, build_corpus
from src.retrieval.tokenizer import tokenize_ayurvedic

CACHE_DIR = PROJECT_ROOT / "data" / "cache"
STORE_FILES = (bm25_store.DEFAULT_INDEX_PATH.name, parent_store.DEFAULT_STORE_PATH.name)
FETCH_BATCH = 100
SAMPLES = 12


def _header(chunk: dict[str, Any]) -> str:
    return (chunk.get("metadata") or {}).get("context_header") or ""


def diff_corpus(children: list[dict[str, Any]], live_chunks: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare a fresh build with the chunks the live stores were built from.

    ``changed``: chunks whose embedded text differs (need a new vector).
    ``metadata_only``: same embedded text, other metadata differs.
    ``unindexed``: chunks with no BM25 tokens, which the BM25 store never
    holds; only Pinecone can tell what they were embedded with.
    ``added`` / ``removed`` / ``text_changed``: chunk ids whose chunking
    changed; any of these means a full rebuild is needed.
    """
    live = {c["chunk_id"]: c for c in live_chunks}
    new_ids = {c["chunk_id"] for c in children}
    unindexed = [c for c in children if c["chunk_id"] not in live
                 and not tokenize_ayurvedic(c.get("bm25_text") or c.get("text", ""))]
    added = sorted(new_ids - set(live) - {c["chunk_id"] for c in unindexed})
    removed = sorted(set(live) - new_ids)
    text_changed, changed, metadata_only = [], [], []
    for chunk in children:
        old = live.get(chunk["chunk_id"])
        if old is None:
            continue
        if chunk.get("text") != old.get("text"):
            text_changed.append(chunk["chunk_id"])
        elif contextual_text(chunk) != contextual_text(old):
            changed.append(chunk)
        elif (chunk.get("metadata") or {}) != (old.get("metadata") or {}):
            metadata_only.append(chunk)
    return {"changed": changed, "metadata_only": metadata_only, "unindexed": unindexed, "added": added,
            "removed": removed, "text_changed": text_changed, "live": live}


def plan(diff: dict[str, Any]) -> dict[str, Any]:
    """Embed calls / tokens / minutes for re-embedding the changed chunks."""
    texts = [contextual_text(c) for c in diff["changed"]]
    tokens = sum(len(t) for t in texts) / 4      # ~4 chars/token, as scripts/reingest.py estimates
    minutes = tokens / settings.cohere_tokens_per_min if settings.cohere_tokens_per_min > 0 else 0.0
    return {"chunks": len(texts), "embed_calls": math.ceil(len(texts) / MAX_BATCH),
            "embed_calls_max": math.ceil((len(texts) + len(diff["unindexed"])) / MAX_BATCH),
            "upsert_batches": math.ceil(len(texts) / 100), "tokens": int(tokens), "minutes": minutes}


def structural_problems(diff: dict[str, Any]) -> list[str]:
    return [f"{len(diff[k])} chunks {label}" for k, label in
            (("added", "added"), ("removed", "removed"), ("text_changed", "with changed text")) if diff[k]]


def print_plan(diff: dict[str, Any], estimate: dict[str, Any], n_children: int) -> None:
    print("AyurKosha: re-embed changed chunks")
    print("=" * 60)
    print(f"Live Pinecone index: {settings.pinecone_index_name}")
    print(f"Chunks in the new build: {n_children} | in the live stores: {len(diff['live'])}")
    problems = structural_problems(diff)
    print("Chunking: " + ("; ".join(problems) + ". A full rebuild is needed (scripts/reingest.py)."
                          if problems else "unchanged (same ids, same text)."))
    by_work = Counter((c.get("metadata") or {}).get("text_name") or "?" for c in diff["changed"])
    works = ", ".join(f"{w}: {n}" for w, n in by_work.most_common())
    print(f"\nEmbedded text changed: {len(diff['changed'])} chunks" + (f" ({works})" if works else ""))
    print(f"Metadata changed, embedded text the same: {len(diff['metadata_only'])} chunks (not re-embedded)")
    if diff["unindexed"]:
        print(f"No BM25 tokens, so not in the BM25 store: {len(diff['unindexed'])} chunks "
              f"({', '.join(c['chunk_id'] for c in diff['unindexed'][:3])}). --run compares their header "
              "with Pinecone's and re-embeds any that differ"
              + (f" (at most {estimate['embed_calls_max']} calls in all)." if estimate['embed_calls_max'] > estimate['embed_calls'] else
                 "; that can't add a call."))
    print(f"\nCohere embed calls: {estimate['embed_calls']} (batches of {MAX_BATCH}) | "
          f"~{estimate['tokens']:,} tokens | ~{estimate['minutes']:.1f} min at "
          f"{settings.cohere_tokens_per_min} tokens/min")
    print(f"Pinecone: {estimate['upsert_batches']} upsert batches, plus fetches to resume and verify. "
          "No Claude calls.")
    print("\nSample header changes (old -> new):")
    pairs = Counter((_header(diff["live"][c["chunk_id"]]), _header(c)) for c in diff["changed"])
    for (old, new), n in pairs.most_common(SAMPLES):
        print(f"  {n:4} x  {old}\n          -> {new}")


def _fetch_headers(ids: list[str], index) -> dict[str, str]:
    """context_header Pinecone holds for each id it has."""
    from src.ingestion.pinecone_store import _with_retry

    out: dict[str, str] = {}
    for i in range(0, len(ids), FETCH_BATCH):
        resp = _with_retry(index.fetch, ids=ids[i:i + FETCH_BATCH], what="fetch")
        vectors = resp.get("vectors", {}) if isinstance(resp, dict) else getattr(resp, "vectors", {})
        for vid, vec in vectors.items():
            meta = vec.get("metadata", {}) if isinstance(vec, dict) else (getattr(vec, "metadata", None) or {})
            out[vid] = meta.get("context_header") or ""
    return out


def save_previous_vectors(ids: list[str], index, path: Path) -> int:
    """Write what Pinecone holds for ``ids`` (values + metadata) as JSON lines; returns the count."""
    from src.ingestion.pinecone_store import _with_retry

    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for i in range(0, len(ids), FETCH_BATCH):
            resp = _with_retry(index.fetch, ids=ids[i:i + FETCH_BATCH], what="fetch")
            vectors = resp.get("vectors", {}) if isinstance(resp, dict) else getattr(resp, "vectors", {})
            for vid, vec in vectors.items():
                get = vec.get if isinstance(vec, dict) else (lambda k, v=vec: getattr(v, k, None))
                f.write(json.dumps({"id": vid, "values": list(get("values") or []),
                                    "metadata": dict(get("metadata") or {})}, ensure_ascii=False) + "\n")
                n += 1
    return n


def promote_stores(staging: Path, cache: Path, backup: Path) -> Path:
    """Back up the live stores into ``backup``, then copy the staged ones into place."""
    backup.mkdir(parents=True, exist_ok=True)
    for name in STORE_FILES:
        if (cache / name).exists():
            shutil.copy2(cache / name, backup / name)
    for name in STORE_FILES:
        shutil.copy2(staging / name, cache / name)
    return backup


def run(corpus: dict[str, Any], cache: Path | None = None) -> int:
    from src.ingestion import embedder, pinecone_store

    cache = cache or CACHE_DIR
    diff = diff_corpus(corpus["children"], bm25_store.load_bm25_index(cache / STORE_FILES[0]).chunks)
    problems = structural_problems(diff)
    if problems:
        print("Refusing: " + "; ".join(problems) + ". Rebuild with scripts/reingest.py.", file=sys.stderr)
        return 1
    staging = cache / "staging" / "reembed"
    staging.mkdir(parents=True, exist_ok=True)
    parent_store.save_parent_store(parent_store.build_parent_store(corpus["parents"]), staging / STORE_FILES[1])
    bm25_store.save_bm25_index(bm25_store.build_bm25_index(corpus["children"]), staging / STORE_FILES[0])

    index = pinecone_store.ensure_index(settings.pinecone_index_name)
    changed = diff["changed"] + diff["unindexed"]
    have = _fetch_headers([c["chunk_id"] for c in changed], index)
    todo = [c for c in changed if have.get(c["chunk_id"]) != _header(c)]
    print(f"{len(changed)} chunks to check; {len(changed) - len(todo)} already carry their header in "
          f"'{settings.pinecone_index_name}'; embedding {len(todo)} "
          f"({math.ceil(len(todo) / MAX_BATCH)} Cohere calls).")
    backup = cache / f"backup_{datetime.now():%Y%m%d_%H%M%S}"
    backup.mkdir(parents=True, exist_ok=False)
    saved = save_previous_vectors([c["chunk_id"] for c in todo], index, backup / "previous_vectors.jsonl")
    print(f"Saved the current vectors of {saved} chunks to {backup / 'previous_vectors.jsonl'}.")
    done = 0
    try:
        for i in range(0, len(todo), MAX_BATCH):
            batch = todo[i:i + MAX_BATCH]
            for chunk, vec in zip(batch, embedder.embed_documents([contextual_text(c) for c in batch])):
                chunk["embedding"] = vec
            done += pinecone_store.upsert_chunks(batch, index=index)
            for chunk in batch:
                chunk.pop("embedding", None)
            print(f"  upserted {done}/{len(todo)}")
    except CohereQuotaExhausted as exc:
        print(f"\nStopped after {done} chunks: {exc}\nRe-run the same command after the quota resets: "
              f"chunks already updated are skipped. Local stores are untouched; the vectors replaced so "
              f"far are saved in {backup}.", file=sys.stderr)
        return 2

    have = _fetch_headers([c["chunk_id"] for c in changed], index)
    stale = [c["chunk_id"] for c in changed if have.get(c["chunk_id"]) != _header(c)]
    if stale:
        print(f"{len(stale)} chunks don't show their new header in Pinecone yet (e.g. {stale[:3]}). "
              "Stores NOT promoted. Re-run the same command.", file=sys.stderr)
        return 3
    promote_stores(staging, cache, backup)
    print(f"\nDone: {len(changed)} chunks carry their new header in '{settings.pinecone_index_name}'; "
          f"staged stores promoted to {cache}. Previous stores backed up to {backup}.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Re-embed chunks whose embedded text changed (dry run by default).")
    parser.add_argument("--run", action="store_true", help="Execute (default: offline dry run).")
    parser.add_argument("--data-dir", default=None, help="Source root (default data/raw).")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    corpus = build_corpus(args.data_dir)
    if args.run:
        sys.exit(run(corpus))
    diff = diff_corpus(corpus["children"], bm25_store.load_bm25_index(CACHE_DIR / STORE_FILES[0]).chunks)
    print_plan(diff, plan(diff), len(corpus["children"]))
    print("\nDRY RUN: nothing written, no API calls. To execute:")
    print("  python scripts/reembed_changed.py --run")


if __name__ == "__main__":
    main()
