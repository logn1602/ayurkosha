"""
AyurKosha: add the ``retrievers`` field to run headers written before it existed.

The value comes from the trace itself: every fused candidate records which
retrievers returned it (semantic.py tags "semantic", keyword.py "keyword",
written as "bm25"), so a run that never saw a tag never called that leg. Only
line 1 of each trace changes; the question lines stay byte for byte. Headers
that already have the field are left alone. Offline: no API calls.

Dry run by default (prints what it would write); --write rewrites the headers.

    python scripts/backfill_retrievers.py data/eval/runs data/eval/heldout/runs
    python scripts/backfill_retrievers.py data/eval/runs data/eval/heldout/runs --write
"""

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.evaluation.traces import observed_retrievers, read_trace, rewrite_header  # noqa: E402


def plan(paths: list[str]) -> list[tuple[Path, list[str] | None, str]]:
    """(trace, retrievers to write or None, note) for every trace under ``paths``."""
    files = sorted({f for p in map(Path, paths) for f in ([p] if p.is_file() else p.rglob("*.jsonl"))})
    out = []
    for path in files:
        meta, qtraces = read_trace(path)
        if "retrievers" in meta:
            out.append((path, None, f"has retrievers {meta['retrievers']}"))
            continue
        found = observed_retrievers(qtraces)
        if not qtraces or not found:
            out.append((path, None, "no fused candidates to read; left alone"))
            continue
        out.append((path, found, f"{meta['config']['name']}: {len(qtraces)} questions"))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Backfill the retrievers field into old run headers.")
    parser.add_argument("paths", nargs="+", help="Trace .jsonl files or folders holding them.")
    parser.add_argument("--write", action="store_true", help="Rewrite the headers (default: dry run).")
    args = parser.parse_args(argv)
    today = date.today().isoformat()
    for path, retrievers, note in plan(args.paths):
        action = "skip" if retrievers is None else ("write" if args.write else "would write")
        print(f"{action:<11} {path}  {retrievers or ''}  ({note})")
        if retrievers is not None and args.write:
            rewrite_header(path, {"retrievers": retrievers, "retrievers_backfilled": today}, after="config")
    return 0


if __name__ == "__main__":
    sys.exit(main())
