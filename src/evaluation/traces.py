"""
AyurKosha — Retrieval Traces
Persists what every eval run retrieved, so it can be rescored later against
any label file with zero API calls, and without the index or stores it ran on.

Each run writes a JSONL file next to its JSON results:

  line 1    {"type": "run", ...}       config, index, the retrievers used,
                                       what the stores contain (detected from
                                       them, not from settings), the query
                                       settings and any mismatch between the
                                       two, retrieval params, labels file +
                                       sha256, start timestamp, status,
                                       questions completed, the questions that
                                       skipped rerank and why (and skips a
                                       resume later fixed), and the run's own
                                       summary
  line 2..  {"type": "question", ...}  id, question, config, the gold sources
                                       used, and the ranked candidates at each
                                       stage: "fused" (RRF), "rerank", "mmr"
                                       (whichever ran), plus which stage, and
                                       how many of it, the metrics scored

Each candidate keeps chunk_id, work (canonical title), source file, text_name,
page and the stage score (rrf_score for fused; rerank_score for rerank, and
for mmr, whose relevance term is the rerank score). Fused candidates also
record which retrievers found them. A question that skipped rerank records why
under ``rerank_skip``.

Headers written before 2026-12-10 had no ``retrievers`` field; it was added
to the committed ones from their fused candidates (``retrievers_backfilled``).

The file is written as the run goes: the header first (status RUNNING), then
one question line appended as each question finishes. When the run ends, or
stops on an error, the whole file is rewritten with the final header (VALID,
INVALID or INCOMPLETE). A RUNNING header means the process was killed.

``rescore`` reuses the eval's own scoring and averaging
(retrieval_metrics.score_retrieval + aggregate), so with the original labels
it reproduces the run's summary exactly.

Build this in: Phase 6
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import settings
from src.evaluation import retrieval_metrics, store_contents
from src.evaluation.aggregate import aggregate

STAGE_SCORE_KEYS = {"fused": "rrf_score", "rerank": "rerank_score", "mmr": "rerank_score"}
RETRIEVAL_PARAMS = ("semantic_retrieve_n", "bm25_retrieve_n", "rrf_k", "rerank_first_pass_n", "top_k_final")
RETRIEVERS = ("semantic", "bm25")
# The tag each retriever puts on its results (semantic.py, keyword.py) -> its header name.
RETRIEVER_TAGS = {"semantic": "semantic", "keyword": "bm25"}


def normalize_retrievers(retrievers) -> list[str]:
    """The retrievers as a header records them: known names only, in RETRIEVERS order."""
    chosen = set(retrievers or ())
    unknown = chosen - set(RETRIEVERS)
    if unknown or not chosen:
        raise ValueError(f"retrievers must be a non-empty subset of {list(RETRIEVERS)}, got {sorted(retrievers or ())}")
    return [r for r in RETRIEVERS if r in chosen]


def observed_retrievers(question_traces: list[dict[str, Any]]) -> list[str]:
    """The retrievers that returned anything in these traces, from the fused candidates' tags."""
    seen = {RETRIEVER_TAGS.get(tag, tag) for t in question_traces
            for c in (t.get("stages") or {}).get("fused", []) for tag in (c.get("retrievers") or [])}
    return [r for r in RETRIEVERS if r in seen] + sorted(seen - set(RETRIEVERS))


def header_retrievers(meta: dict[str, Any]) -> list[str]:
    """The retrievers a run used; a header from before the field existed means both."""
    return list(meta.get("retrievers") or RETRIEVERS)


def labels_sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def candidate(chunk: dict[str, Any], stage: str) -> dict[str, Any]:
    """Serializable record of one ranked candidate at one stage."""
    meta = chunk.get("metadata") or {}
    out = {
        "chunk_id": chunk.get("chunk_id"),
        "parent_id": chunk.get("parent_id") or meta.get("parent_id"),
        "work": retrieval_metrics.chunk_work_key(chunk),
        "source": meta.get("source"),
        "text_name": meta.get("text_name"),
        "page": meta.get("page"),
        "score": chunk.get(STAGE_SCORE_KEYS[stage]),
    }
    if stage == "fused":
        out["retrievers"] = chunk.get("retrievers")
    return out


def question_trace(item: dict[str, Any], config_name: str, retrieved: dict[str, Any]) -> dict[str, Any]:
    stages = retrieved.get("stages") or {}
    return {
        "type": "question",
        "id": item.get("id"),
        "question": item.get("question"),
        "gold_works": item.get("gold_works", []),
        "gold_passages": item.get("gold_passages", []),
        "config": config_name,
        "scored_stage": retrieved.get("scored_stage"),
        "scored_n": len(retrieved.get("scored") or []),
        "rerank_skipped": retrieved.get("rerank_skipped", False),
        **({"rerank_skip": retrieved["rerank_skip"]} if retrieved.get("rerank_skip") else {}),
        "hyde_passage": retrieved.get("hyde_passage"),
        "stages": {name: [candidate(c, name) for c in chunks] for name, chunks in stages.items()},
    }


def retrieval_params() -> dict[str, Any]:
    """The current retrieval parameters, as a run header records them."""
    return {p: getattr(settings, p) for p in RETRIEVAL_PARAMS}


def run_metadata(config: dict[str, Any], dataset_path: str | Path, n_questions: int,
                 status: str, summary: dict[str, Any], timestamp: str | None = None,
                 completed: int | None = None, resumed_at: list[str] | None = None,
                 stores: dict[str, Any] | None = None, retrievers: list[str] | None = None,
                 rerank_skipped: list[dict[str, Any]] | None = None,
                 rerank_skips_resolved: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The run header. ``timestamp`` is when the run started (default: now);
    ``completed`` counts the questions finished so far (default: all).

    ``retrievers`` are the legs fused (default both). ``rerank_skipped``
    lists each question scored on the unranked list, with the reason, the
    requests sent and the error; ``rerank_skips_resolved`` lists earlier
    skips a resume re-ran successfully, with when.

    How the corpus was built is recorded under ``stores``, as detected from
    the stores themselves (store_contents.describe_stores), never from
    settings; ``query_settings`` are the settings the queries ran with, and
    ``store_query_mismatches`` lists where the two disagree.
    """
    query = store_contents.query_settings()
    meta = {
        "type": "run",
        "timestamp": timestamp or datetime.now().isoformat(timespec="seconds"),
        "config": config,
        "retrievers": normalize_retrievers(retrievers or RETRIEVERS),
        "index": settings.pinecone_index_name,
        "query_settings": query,
        "retrieval_params": retrieval_params(),
        "labels_file": str(dataset_path),
        "labels_sha256": labels_sha256(dataset_path),
        "n_questions": n_questions,
        "completed": n_questions if completed is None else completed,
        "status": status,
        "rerank_skipped_questions": list(rerank_skipped or []),
        "summary": summary,
    }
    if rerank_skips_resolved:
        meta["rerank_skips_resolved"] = list(rerank_skips_resolved)
    if stores is not None:
        meta["stores"] = stores
        meta["store_query_mismatches"] = store_contents.query_mismatches(stores, query)
    if resumed_at:
        meta["resumed_at"] = list(resumed_at)
    return meta


def write_trace(path: str | Path, meta: dict[str, Any], traces: list[dict[str, Any]]) -> Path:
    """Write a whole trace file. Atomic: a crash mid-write leaves the old file intact."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for line in [meta, *traces]:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return path


def append_trace(path: str | Path, trace: dict[str, Any]) -> None:
    """Append one question's trace line and flush it to disk."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(trace, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_trace(path: str | Path, allow_truncated: bool = False) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(run metadata, question traces) from a trace JSONL file.

    With ``allow_truncated``, an unreadable last line (a run killed mid-write)
    is dropped instead of raising.
    """
    with open(path, encoding="utf-8") as f:
        raw = [line for line in f if line.strip()]
    lines = []
    for n, line in enumerate(raw):
        try:
            lines.append(json.loads(line))
        except json.JSONDecodeError:
            if allow_truncated and 0 < n == len(raw) - 1:
                break
            raise
    if not lines or lines[0].get("type") != "run":
        raise ValueError(f"{path} is not a retrieval trace (missing run header).")
    return lines[0], [line for line in lines[1:] if line.get("type") == "question"]


def rewrite_header(path: str | Path, fields: dict[str, Any], after: str | None = None) -> dict[str, Any]:
    """Add or replace fields in a trace's run header; every other line is kept byte for byte.

    New keys go right after the key ``after`` when given (else at the end).
    Atomic, like write_trace. Returns the new header.
    """
    path = Path(path)
    with open(path, encoding="utf-8") as f:
        first, rest = f.readline(), f.read()
    meta = json.loads(first)
    if meta.get("type") != "run":
        raise ValueError(f"{path} is not a retrieval trace (missing run header).")
    new: dict[str, Any] = {}
    for key, value in meta.items():
        new[key] = fields.get(key, value)
        if key == after:
            new.update({k: v for k, v in fields.items() if k not in meta})
    new.update({k: v for k, v in fields.items() if k not in new})
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(new, ensure_ascii=False) + "\n" + rest)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return new


def read_trace_header(path: str | Path) -> dict[str, Any]:
    """Just the run header (line 1) of a trace file."""
    with open(path, encoding="utf-8") as f:
        meta = json.loads(f.readline() or "{}")
    if meta.get("type") != "run":
        raise ValueError(f"{path} is not a retrieval trace (missing run header).")
    return meta


def load_labels(path: str | Path) -> dict[str, list[str]]:
    """{question id: gold_works} (work-level gold) from an eval dataset file."""
    with open(path, encoding="utf-8") as f:
        return {item["id"]: item.get("gold_works", []) for item in json.load(f)}


def load_gold_passages(path: str | Path) -> dict[str, list[str]]:
    """{question id: gold_passages} (passage-level gold, parent chunk ids) from an eval dataset file.

    Not provenance.supporting_chunk_ids: that is the labels' evidence, and for
    the treatment rows it holds whole Formulary monograph sets that stay
    work-level gold only (see LABELING_CRITERIA.md).
    """
    with open(path, encoding="utf-8") as f:
        return {item["id"]: item.get("gold_passages") or [] for item in json.load(f)}


def scored_chunks(trace: dict[str, Any]) -> list[dict[str, Any]]:
    """The exact ranked list the run's metrics were computed on, as chunk-like dicts."""
    stage = trace.get("scored_stage")
    cands = (trace.get("stages") or {}).get(stage, [])[: trace.get("scored_n", 0)]
    return [{"chunk_id": c["chunk_id"], "parent_id": c.get("parent_id"),
             "metadata": {"text_name": c.get("text_name"), "source": c.get("source"), "page": c.get("page")}}
            for c in cands]


def first_gold_rank(trace: dict[str, Any], gold_works: list[str]) -> int | None:
    """1-based rank of the first gold-work chunk in the scored list, or None."""
    relevant = retrieval_metrics.relevant_keys(gold_works)
    for rank, chunk in enumerate(scored_chunks(trace), start=1):
        if retrieval_metrics.chunk_work_key(chunk) in relevant:
            return rank
    return None


def first_passage_rank(trace: dict[str, Any], supporting_ids: list[str]) -> int | None:
    """1-based rank of the first scored chunk hitting a supporting passage, or None."""
    return retrieval_metrics.first_passage_rank(scored_chunks(trace), supporting_ids)


def rescore(meta: dict[str, Any], traces: list[dict[str, Any]], labels: dict[str, list[str]],
            k: int | None = None, supporting: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Recompute retrieval metrics for a saved run against ``labels``.

    With ``supporting`` ({id: supporting parent ids}), also passage-level
    metrics. Questions missing from ``labels`` are skipped (and listed).
    Returns {"summary", "per_question", "missing"}.
    """
    k = k or meta["config"]["k"]
    records, per_question, missing = [], {}, []
    for t in traces:
        if t["id"] not in labels:
            missing.append(t["id"])
            continue
        gold, chunks = labels[t["id"]], scored_chunks(t)
        metrics = retrieval_metrics.score_retrieval(chunks, gold, k)
        record = {"id": t["id"], "rerank_skipped": t.get("rerank_skipped", False), "retrieval": metrics}
        per_question[t["id"]] = {**metrics, "first_gold_rank": first_gold_rank(t, gold)}
        passage = retrieval_metrics.score_passages(chunks, (supporting or {}).get(t["id"]) or [], k)
        if passage is not None:
            record["passage"] = passage
            per_question[t["id"]]["passage"] = {
                **passage, "first_rank": first_passage_rank(t, supporting[t["id"]])}
        records.append(record)
    return {"summary": aggregate(records), "per_question": per_question, "missing": missing}


# ── summary table ─────────────────────────────────────────────────────

# Pipelines whose scored list is only k deep, so full-list MRR = MRR@k there.
FULL_LIST_MRR_NA = frozenset({"rerank_mmr"})


def _fmt(vals: list[float]) -> str:
    if not vals:
        return "n/a"
    if len(vals) == 1:
        return f"{vals[0]:.3f}"
    return f"{sum(vals) / len(vals):.3f} ({min(vals):.3f}-{max(vals):.3f})"


def summary_table(groups: list[tuple[str, list[tuple[dict[str, Any], dict[str, Any]]]]]) -> list[str]:
    """Markdown table of Hit@k, Recall@k, MRR@k (headline) and full-list MRR@n per config.

    ``groups`` is [(label, [(run metadata, summary), ...])]; repeated runs show
    as mean (min-max). MRR@n is n/a for rerank_mmr, whose scored list is k deep.
    """
    metas = [meta for _, runs in groups for meta, _ in runs]
    k = metas[0]["config"]["k"] if metas else settings.top_k_final
    n = ((metas[0].get("retrieval_params") or {}).get("rerank_first_pass_n") if metas else None) \
        or settings.rerank_first_pass_n
    lines = [f"| config | Hit@{k} work | Recall@{k} work | MRR@{k} work | Hit@{k} passage | "
             f"Recall@{k} passage | MRR@{k} passage | MRR@{n} work |", "|---|---|---|---|---|---|---|---|"]
    for label, runs in groups:
        def vals(section, key):
            return [s[section][key] for _, s in runs
                    if isinstance((s.get(section) or {}).get(key), (int, float))]
        full = ("n/a" if any(m["config"]["pipeline"] in FULL_LIST_MRR_NA for m, _ in runs)
                else _fmt(vals("retrieval", "mrr")))
        lines.append(f"| {label} | {_fmt(vals('retrieval', 'hit_rate'))} | {_fmt(vals('retrieval', 'recall_at_k'))} | "
                     f"{_fmt(vals('retrieval', 'mrr_at_k'))} | {_fmt(vals('passage', 'hit_rate'))} | "
                     f"{_fmt(vals('passage', 'recall_at_k'))} | {_fmt(vals('passage', 'mrr_at_k'))} | {full} |")
    lines.append(f"\n**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict "
                 f"bound): a chunk counts only if its parent is a supporting passage, or it is within "
                 f"±{retrieval_metrics.PASSAGE_PAGE_WINDOW} page of one in the same source file; passage "
                 f"Recall@{k} is the share of supporting passages covered, capped at {k}/(set size) for large "
                 f"sets. MRR@{k} is the headline MRR at both levels (first hit within the top {k}). "
                 f"MRR@{n} uses the whole {n}-deep scored list; n/a for rerank_mmr, whose list is only {k} long.")
    return lines


# ── per-question breakdown ────────────────────────────────────────────

def _rank_cell(ranks: list[int | None]) -> str:
    return "/".join(str(r) if r else "-" for r in ranks)


def _compare_cell(base: int | None, other: int | None) -> str:
    """'+' other ranks gold higher (better), '-' lower, '=' same, '.' neither finds it."""
    if base is None and other is None:
        return "."
    if base is None:
        return "+"
    if other is None:
        return "-"
    return "+" if other < base else "-" if other > base else "="


def per_question_table(columns: list[tuple[str, list[list[dict[str, Any]]]]], labels: dict[str, list[str]],
                       comparisons: tuple[tuple[str, str], ...] = (),
                       supporting: dict[str, list[str]] | None = None) -> list[str]:
    """Markdown table: rank of the first gold hit per question, per column.

    Work level by default; with ``supporting`` ({id: supporting parent ids}),
    passage level instead (rank of the first chunk hitting a supporting
    passage). ``columns`` is [(label, [question traces of run 1, run 2, ...])];
    repeated runs (HyDE) show as r1/r2/r3. ``comparisons`` [(base, other)] add
    a column marking where ``other`` ranks the hit better (+) or worse (-)
    than ``base`` (single-run columns only).
    """
    def rank_of(t):
        if supporting is not None:
            return first_passage_rank(t, supporting.get(t["id"]) or [])
        return first_gold_rank(t, labels[t["id"]])

    def gold_cell(qid):
        if supporting is not None:
            return f"{len(supporting.get(qid) or [])} passages"
        return ", ".join(labels[qid])

    ranks: dict[str, dict[str, list[int | None]]] = {}
    for label, runs in columns:
        for run in runs:
            for t in run:
                if t["id"] in labels:
                    ranks.setdefault(t["id"], {}).setdefault(label, []).append(rank_of(t))
    head = ["id", "gold"] + [label for label, _ in columns] + [f"{o} vs {b}" for b, o in comparisons]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    tally = {c: {"+": 0, "-": 0, "=": 0, ".": 0} for c in comparisons}
    for qid in sorted(ranks):
        row = [qid, gold_cell(qid)] + [_rank_cell(ranks[qid].get(label, [])) for label, _ in columns]
        for c in comparisons:
            base, other = (ranks[qid].get(x, [None])[0] for x in c)
            mark = _compare_cell(base, other)
            tally[c][mark] += 1
            row.append(mark)
        lines.append("| " + " | ".join(row) + " |")
    for (b, o), t in tally.items():
        lines.append(f"\n{o} vs {b}: better {t['+']}, worse {t['-']}, same {t['=']}, neither finds gold {t['.']}")
    what = ("chunk hitting a supporting passage (parent id, or ±1 page in the same file)"
            if supporting is not None else "gold-work chunk")
    lines.append(f"\nCells: rank of the first {what} in the scored list (1 = top; '-' = not in it). "
                 "Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.")
    return lines
