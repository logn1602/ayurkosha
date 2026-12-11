"""
AyurKosha: chapter-level passage gold (offline, no API calls)

The rule (data/eval/LABELING_CRITERIA.md, 2a): on clinical and classical rows
(the disease, procedure and regimen questions) a cited Sushruta or Ashtanga
Hridaya page stands for its whole chapter. The row's ``gold_passages`` get
every parent chunk of that chapter, and ``gold_chapters`` records the span.
Pharmacopoeia and formulation rows stay page-level, and so do Pharmacopoeia
and Formulary pages on any row. It applies to both label files, the main set
and the held-out set.

Chapters are read from the context headers (the same code that heads the
chunks), so gold and headers agree: a parent is in the chapter when one of
its chunks is headed with it.

A chapter longer than MAX_CHAPTER_PAGES keeps only its cited pages, as a
guard against mixed-topic chapters (Sushruta Sutrasthana 46 runs ~100 pages),
unless it is a listed single-topic chapter. A cited page outside any chapter
(front or back matter) also stays page-level.

Usage:
    python scripts/build_chapter_passages.py            # report only
    python scripts/build_chapter_passages.py --write    # also update the label files
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.evaluation.retrieval_metrics import parse_support_id  # noqa: E402
from src.ingestion.chunkers import (CHILD_CHUNK_SIZE, CHILD_OVERLAP, PARENT_CHUNK_SIZE, PARENT_OVERLAP,  # noqa: E402
                                    _WordLocator, split_text)
from src.ingestion.context_headers import annotate_context, header_parts  # noqa: E402

STORE = Path("data/cache/parent_store.json")
DATASETS = (Path("data/eval/eval_dataset.json"), Path("data/eval/heldout/eval_heldout.json"))
# Source-file prefix -> work: the works whose chapters stand in for a cited page.
WORKS = {"sushruta": "Sushruta Samhita", "ashtanga_hridaya": "Ashtanga Hridaya"}
CHAPTER_CATEGORIES = ("clinical", "classical")
MAX_CHAPTER_PAGES = 25
SINGLE_TOPIC = {("sushruta_samhita_vol_3.pdf", "Uttaratantra, Chapter 39")}     # Jvara: one disease throughout
# Chapters the reviewer added without a cited page (2026-10-30).
REVIEWER_CHAPTERS = {
    # Madhumeha is one of the 20 Prameha types, so its treatment chapter answers
    # "how is Prameha managed".
    "eval_019": [("sushruta_samhita_vol_2.pdf", "Chikitsasthana, Chapter 13")],
}
# A chapter section: "Chikitsasthana, Chapter 9" (Sushruta), "Sutrasthana, Sneha-Vidhi Adhyaya (16)"
# (Ashtanga Hridaya). Front matter ("Sutrasthana") and back matter ("Annexure IV") are not chapters.
_CHAPTER_RE = re.compile(r"(, Chapter \d+|Adhyaya \(\d+\))$")
_PART_RE = re.compile(r"_P(\d+)$")


def work_of(source: str) -> str | None:
    """The work whose chapters can be gold, for a source file name; None for any other."""
    return next((work for prefix, work in WORKS.items() if source.startswith(prefix)), None)


def _source(pid: str) -> str:
    stem, _ = parse_support_id(pid)
    return stem[: -len("_pdf")] + ".pdf"


def _page(pid: str) -> int:
    return parse_support_id(pid)[1]


def _order(pid: str) -> tuple[int, int]:
    """Page, then parent index: a stable order for the ids written to the dataset."""
    return _page(pid), int(_PART_RE.search(pid).group(1))


def chunk_chapters(store: dict) -> tuple[dict, dict]:
    """({(source, page): Counter of chapters of its chunks}, {(source, chapter): {parent ids}})."""
    pages = defaultdict(list)
    for pid, parent in store.items():
        meta = parent["metadata"]
        if work_of(meta["source"]):
            pages[(meta["source"], meta.get("page") or 0)].append((int(_PART_RE.search(pid).group(1)), pid, parent["text"]))
    records = [{"text": "\n".join(t for _, _, t in sorted(pages[k])),
                "metadata": {"source": k[0], "page": k[1], "text_name": work_of(k[0])}} for k in sorted(pages)]
    annotate_context(records)
    by_page, by_chapter = defaultdict(Counter), defaultdict(set)
    for record in records:
        key = (record["metadata"]["source"], record["metadata"]["page"])
        ids = [pid for _, pid, _ in sorted(pages[key])]
        loc = _WordLocator(record["text"])
        for pi, ptext in enumerate(split_text(record["text"], PARENT_CHUNK_SIZE, PARENT_OVERLAP)):
            for ctext in split_text(ptext, CHILD_CHUNK_SIZE, CHILD_OVERLAP):
                section = header_parts(record["context"], loc.midpoint(ctext))[1]
                if _CHAPTER_RE.search(section):
                    by_page[key][section] += 1
                    by_chapter[(key[0], section)].add(ids[min(pi, len(ids) - 1)])
    return by_page, by_chapter


def plan_row(item: dict[str, Any], by_page: dict, by_chapter: dict) -> dict[str, Any] | None:
    """What the rule gives one row, or None if the rule doesn't apply to it.

    Returns {"gold_passages", "gold_chapters", "lines"}: the row's new passage gold,
    its chapter spans and report lines. Passages of other works keep their place first.
    """
    if item["category"] not in CHAPTER_CATEGORIES:
        return None
    qid, gold = item["id"], item["gold_passages"]
    cited = [c for c in item["provenance"]["supporting_chunk_ids"] if work_of(_source(c)) and c in gold]
    groups: dict[tuple[str, str], list[str]] = {}       # chapter (or a page outside chapters) -> cited ids
    lines = []
    for pid in cited:
        source, page = _source(pid), _page(pid)
        counts = by_page.get((source, page))
        if not counts:
            groups.setdefault((source, f"p{page}, outside any chapter"), []).append(pid)
            continue
        chapter = counts.most_common(1)[0][0]
        if len(counts) > 1:
            lines.append(f"{qid}   note: p{page} holds {dict(counts)}; taken as {chapter}")
        groups.setdefault((source, chapter), []).append(pid)
    for key in REVIEWER_CHAPTERS.get(qid, []):
        groups.setdefault(key, [])

    passages, spans = [], []
    for (source, chapter), ids_cited in groups.items():
        ids = sorted(by_chapter.get((source, chapter), ()), key=_order)
        where = f"{qid} {item['category']:9} {work_of(source):16} {chapter:44}"
        if not ids:
            passages += ids_cited
            lines.append(f"{where} page-level: {len(ids_cited)} cited parents")
            continue
        first, last = _page(ids[0]), _page(ids[-1])
        n_pages = last - first + 1
        why = "added by the reviewer, no cited page" if not ids_cited else \
            "cited " + ", ".join(f"p{_page(c)}" for c in ids_cited)
        if n_pages > MAX_CHAPTER_PAGES and (source, chapter) not in SINGLE_TOPIC:
            passages += ids_cited
            lines.append(f"{where} p{first}-{last}: {n_pages} pages, over the cap: page-level ({why})")
            continue
        passages += [p for p in ids if p not in passages]
        spans.append({"source": source, "chapter": chapter, "first_page": first, "last_page": last})
        cap = ", over the cap, single-topic" if n_pages > MAX_CHAPTER_PAGES else ""
        lines.append(f"{where} p{first}-{last}: {n_pages} pages, {len(ids)} parents{cap} ({why})")
    others = [p for p in gold if not work_of(_source(p))]
    return {"gold_passages": others + passages, "gold_chapters": spans, "lines": lines}


def apply_plan(item: dict[str, Any], plan: dict[str, Any]) -> bool:
    """Write a row's planned gold into it; True if anything changed."""
    before = (item["gold_passages"], item.get("gold_chapters", []))
    item["gold_passages"] = plan["gold_passages"]
    item.pop("gold_chapters", None)
    if plan["gold_chapters"]:
        item["gold_chapters"] = plan["gold_chapters"]
    return before != (item["gold_passages"], item.get("gold_chapters", []))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="update gold_passages and gold_chapters in the label files")
    args = parser.parse_args()

    by_page, by_chapter = chunk_chapters(json.loads(STORE.read_text(encoding="utf-8")))
    for path in DATASETS:
        data = json.loads(path.read_text(encoding="utf-8"))
        print(f"\n== {path}")
        changed = []
        for item in data:
            plan = plan_row(item, by_page, by_chapter)
            if plan is None:
                continue
            print("\n".join(plan["lines"]))
            n_before = len(item["gold_passages"])
            if apply_plan(item, plan):
                changed.append(f"{item['id']} ({n_before} -> {len(item['gold_passages'])} passages)")
        print(f"Labels change on {len(changed)} rows: {', '.join(changed) or 'none'}")
        if args.write and changed:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
