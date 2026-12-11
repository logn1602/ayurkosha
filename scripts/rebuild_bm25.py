"""
AyurKosha: rebuild the BM25 store offline
For a change to what BM25 indexes (tokenizer, synonyms, header items) that
leaves the chunks themselves alone. Builds the corpus with the current code
and settings, builds a new BM25 index from it, and swaps it in for the live
one after backing that up. No API calls: Pinecone, the embeddings and the
parent store are not touched.

It refuses when the chunks changed (added, removed, or with different text
or metadata, headers included): their vectors would be stale too. Use
scripts/reembed_changed.py for header changes, scripts/reingest.py for
chunking changes.

DEFAULT IS A DRY RUN: nothing written. It prints how many chunks' BM25
tokens change, per work.

  python scripts/rebuild_bm25.py          # dry run
  python scripts/rebuild_bm25.py --run    # build, back up, promote

--run steps:
  1. build the corpus and the BM25 index; save it to data/cache/staging/bm25/
  2. copy the live data/cache/bm25_index.pkl to data/cache/backup_<timestamp>/
  3. copy the staged index into place and check it loads
"""

import argparse
import logging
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
from src.ingestion import bm25_store
from src.ingestion.pipeline import PROJECT_ROOT, build_corpus

CACHE_DIR = PROJECT_ROOT / "data" / "cache"
INDEX_FILE = bm25_store.DEFAULT_INDEX_PATH.name


def compare(new: bm25_store.BM25Index, live: bm25_store.BM25Index) -> dict[str, Any]:
    """How a new BM25 index differs from the live one, chunk by chunk.

    Returns {"added", "removed", "changed"} (chunk ids whose payload, i.e. text
    or metadata, differs) and "tokens_changed" (ids whose indexed tokens differ),
    with "tokens_changed_by_work" counting those per work.
    """
    old_pos = {c["chunk_id"]: i for i, c in enumerate(live.chunks)}
    new_pos = {c["chunk_id"]: i for i, c in enumerate(new.chunks)}
    added = sorted(set(new_pos) - set(old_pos))
    removed = sorted(set(old_pos) - set(new_pos))
    changed, tokens_changed = [], []
    by_work: Counter = Counter()
    for cid, i in new_pos.items():
        j = old_pos.get(cid)
        if j is None:
            continue
        if new.chunks[i] != live.chunks[j]:
            changed.append(cid)
        if new._bm25.doc_freqs[i] != live._bm25.doc_freqs[j]:
            tokens_changed.append(cid)
            by_work[(new.chunks[i].get("metadata") or {}).get("text_name") or "?"] += 1
    return {"added": added, "removed": removed, "changed": sorted(changed),
            "tokens_changed": tokens_changed, "tokens_changed_by_work": dict(by_work.most_common())}


def problems(diff: dict[str, Any]) -> list[str]:
    """Chunk changes a BM25-only rebuild must not make (their vectors would be stale)."""
    return [f"{len(diff[k])} chunks {label} (e.g. {diff[k][:3]})" for k, label in
            (("added", "added"), ("removed", "removed"), ("changed", "with changed text or metadata"))
            if diff[k]]


def print_plan(diff: dict[str, Any], n_new: int, n_live: int) -> None:
    print("AyurKosha: BM25 rebuild plan")
    print("=" * 60)
    print("Settings: " + ", ".join(f"{f}={getattr(settings, f)}" for f in bm25_store.BUILD_FLAGS))
    print(f"Chunks: {n_new} in the new index, {n_live} in the live one")
    print(f"Chunks whose BM25 tokens change: {len(diff['tokens_changed'])}")
    for work, n in diff["tokens_changed_by_work"].items():
        print(f"  {work:40} {n}")
    for problem in problems(diff):
        print(f"PROBLEM: {problem}")
    print("No API calls; Pinecone and the parent store are not touched.")


def promote(staged: Path, cache: Path) -> Path:
    """Back up the live index, then copy the staged one into place. Returns the backup dir."""
    backup = cache / f"backup_{datetime.now():%Y%m%d_%H%M%S}"
    backup.mkdir(parents=True, exist_ok=False)
    if (cache / INDEX_FILE).exists():
        shutil.copy2(cache / INDEX_FILE, backup / INDEX_FILE)
    shutil.copy2(staged, cache / INDEX_FILE)
    return backup


def run(corpus: dict[str, Any], cache: Path | None = None) -> int:
    cache = cache or CACHE_DIR
    live = bm25_store.load_bm25_index(cache / INDEX_FILE)
    new = bm25_store.build_bm25_index(corpus["children"])
    diff = compare(new, live)
    print_plan(diff, len(new), len(live))
    found = problems(diff)
    if found:
        print("Refusing: " + "; ".join(found) + ". Re-embed (scripts/reembed_changed.py) or re-ingest "
              "(scripts/reingest.py) instead.", file=sys.stderr)
        return 1
    staged = cache / "staging" / "bm25" / INDEX_FILE
    bm25_store.save_bm25_index(new, staged)
    backup = promote(staged, cache)
    loaded = bm25_store.load_bm25_index(cache / INDEX_FILE)
    if len(loaded) != len(new) or loaded.build_info != new.build_info:
        print(f"The promoted index doesn't match the one built. Restore it from {backup}.", file=sys.stderr)
        return 2
    print(f"\nDone: new BM25 index in {cache / INDEX_FILE}. Previous index backed up to {backup}.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Rebuild the BM25 store offline (dry run by default).")
    parser.add_argument("--run", action="store_true", help="Build, back up and promote (default: dry run).")
    parser.add_argument("--data-dir", default=None, help="Source root (default data/raw).")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    corpus = build_corpus(args.data_dir)
    if args.run:
        sys.exit(run(corpus))
    live = bm25_store.load_bm25_index(CACHE_DIR / INDEX_FILE)
    new = bm25_store.build_bm25_index(corpus["children"])
    print_plan(compare(new, live), len(new), len(live))
    print("\nDRY RUN: nothing written. To execute:")
    print("  python scripts/rebuild_bm25.py --run")


if __name__ == "__main__":
    main()
