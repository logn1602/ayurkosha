"""
AyurKosha — Clean Retrieval Comparison (before / after re-ingestion)
Runs the retrieval eval per configuration and prints hit rate, Recall@k and
MRR. Two phases bracket the re-ingestion (scripts/reingest.py):

  before   OLD index + OLD local stores, NEW labels, every new text flag OFF
           (font map, folding + romanization keys, glued-word split, headers),
           so queries tokenize the way the old index was built.
           Configs: rrf, rerank.
  after    NEW index + NEW stores, flags as configured (on).
           Configs: rrf, rerank, rerank_mmr, rerank_hyde.
  recheck  after a later change to the index or stores (e.g. re-embedded
           chunks), the same as "after" but rrf and rerank only, compared
           with the latest complete "recheck" folder, or "after" if there
           is none yet.
           Configs: rrf, rerank.

Clean runs are deterministic (identical across repeats), so every config runs
once; only HyDE configs repeat (--hyde-runs, default 3), because Claude's
passages vary run to run.

Before running, the phase is checked against the data it would read: the
Pinecone vector count must equal the local BM25 chunk count, and the stores
must be the right generation (old: no context headers; new: headers). A
mismatch, e.g. new stores with the old index, aborts. What the stores contain
is detected from the data (src/evaluation/store_contents.py: source files,
headers, font map, BM25 folding and splitting), printed in the dry run and
recorded in every run header and comparison.json; the phase also aborts if
the query settings don't match the store build (e.g. folded queries on an
unfolded index).

Each phase saves everything to a tracked folder, data/eval/runs/<phase>_<ts>/:
every run's results + retrieval trace (ranked candidates per stage, per
question; see src/evaluation/traces.py), per_question.md and comparison.json.
Commit that folder: scripts/rescore.py can rescore it against any label file
with no API calls, so the "before" run never needs the old index or stores
again. Summaries and the per-question breakdown (rank of the first gold hit
per question and config) are computed from the traces against the current
labels; the "after" phase includes the latest "before" run, rescored the same
way.

Default is a DRY RUN: offline, prints the phase plan, the call estimate and
the full budget (before + re-ingest + after). Pass --run to execute. Aborts
on the first INVALID run (rerank skipped) or an exhausted Cohere quota.

Every finished question is saved as it completes, so a stopped phase loses
nothing: --resume continues the newest <phase>_* folder (or the one named),
keeping finished runs and picking a stopped run up at its next question. With
--resume and no --run, the dry run prints what is left and what it will cost.

Run: python scripts/run_comparison.py --phase before          # plan only
     python scripts/run_comparison.py --phase before --run
     python scripts/run_comparison.py --phase before --resume  # plan for what's left
     python scripts/run_comparison.py --phase before --run --resume
     python scripts/run_comparison.py --phase after --run
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover
    pass

from config.settings import settings
from src.evaluation.run_eval import (DEFAULT_DATASET, PROJECT_ROOT, ResumeMismatch, load_checkpoint, load_dataset,
                                     run_eval)
from src.evaluation.store_contents import (COUNT_TOLERANCE, describe_stores, query_mismatches, query_settings,
                                           summary_line)
from src.evaluation.traces import (load_gold_passages, load_labels, per_question_table, read_trace,
                                   read_trace_header, rescore, summary_table)
from src.ingestion import embedder

CONFIGS = {
    "rrf": {"pipeline": "rrf", "use_hyde": False},
    "rerank": {"pipeline": "rerank", "use_hyde": False},
    "rerank_mmr": {"pipeline": "rerank_mmr", "use_hyde": False},
    "rerank_hyde": {"pipeline": "rerank", "use_hyde": True},
}
PHASES = {
    "before": ["rrf", "rerank"],
    "after": ["rrf", "rerank", "rerank_mmr", "rerank_hyde"],
    "recheck": ["rrf", "rerank"],
}
# The phases each phase is compared with, first one with a complete folder wins
# (its runs are shown as "<baseline>:<config>").
BASELINE = {"after": ("before",), "recheck": ("recheck", "after")}
# The flags whose effect the old index predates; all forced off in "before".
NEW_TEXT_FLAGS = ("apply_font_char_map", "bm25_fold_diacritics", "split_glued_ocr_words",
                  "contextual_chunk_headers")
# From the scripts/reingest.py dry run on 2026-10-29 (7 files, 22,718 chunks).
REINGEST_EMBED_CALLS = 237
TRIAL_CALLS_PER_MONTH = 1000
RUNS_DIR = PROJECT_ROOT / "data" / "eval" / "runs"      # tracked: commit each phase's folder


def runs_for(config: str, hyde_runs: int) -> int:
    return hyde_runs if CONFIGS[config]["use_hyde"] else 1


def estimate_calls(configs: list[str], n_questions: int, cached_queries: int, hyde_runs: int = 3,
                   remaining: dict[str, int] | None = None) -> dict:
    """Estimate API calls for one phase (embedding cache on).

    Per question: query embed (once ever; cached afterwards and shared by every
    config and both phases); rerank (every run of every config but rrf); MMR
    candidate embed batch (first rerank_mmr run; MMR itself uses rerank scores,
    not a query embed); HyDE passage embed + Claude call (every HyDE run:
    passages differ per run, so they never hit the cache).

    ``remaining`` ({config: questions left across its runs}) replaces
    runs x questions when resuming a phase.
    """
    cohere = {"query_embed": max(0, n_questions - cached_queries), "rerank": 0, "mmr_embed": 0, "hyde_embed": 0}
    claude = 0
    for name in configs:
        cfg = CONFIGS[name]
        left = remaining.get(name, 0) if remaining is not None else runs_for(name, hyde_runs) * n_questions
        if cfg["pipeline"] != "rrf":
            cohere["rerank"] += left
        if cfg["pipeline"] == "rerank_mmr":
            cohere["mmr_embed"] += left          # rerank_mmr runs once, so left <= n_questions
        if cfg["use_hyde"]:
            cohere["hyde_embed"] += left
            claude += left
    cohere["total"] = sum(cohere.values())
    return {"cohere": cohere, "claude_haiku": claude}


def full_budget(n_questions: int, cached_queries: int, hyde_runs: int = 3) -> dict:
    """Cohere calls for the whole sequence: before run -> re-ingest -> after run."""
    before = estimate_calls(PHASES["before"], n_questions, cached_queries, hyde_runs)
    after = estimate_calls(PHASES["after"], n_questions, n_questions, hyde_runs)   # queries cached by then
    total = before["cohere"]["total"] + REINGEST_EMBED_CALLS + after["cohere"]["total"]
    return {"before": before["cohere"]["total"], "reingest": REINGEST_EMBED_CALLS, "after": after["cohere"]["total"],
            "total": total, "margin": TRIAL_CALLS_PER_MONTH - total, "claude_haiku": after["claude_haiku"]}


# COUNT_TOLERANCE (store_contents): the live index holds 1 stray vector (46,827 vs 46,826 chunks).


def consistency_error(phase: str, n_vectors: int, n_chunks: int, stores_have_headers: bool) -> str | None:
    """Why the index/stores don't fit the phase, or None if they do.

    Counts must agree within COUNT_TOLERANCE: mixing builds differs by
    thousands (old 46,827 vectors vs new 22,718 chunks), a stray vector by one.
    """
    if abs(n_vectors - n_chunks) > COUNT_TOLERANCE * max(n_chunks, 1):
        return (f"Pinecone index '{settings.pinecone_index_name}' has {n_vectors} vectors but the local BM25 "
                f"store has {n_chunks} chunks: index and stores are from different builds.")
    if phase == "before" and stores_have_headers:
        return "The local stores are the NEW build (chunks carry context headers); 'before' needs the old ones."
    if phase in ("after", "recheck") and not stores_have_headers:
        return (f"The local stores are the OLD build (no context headers); run '{phase}' once reingest.py "
                "has promoted.")
    return None


def _local_stores() -> dict | None:
    """What the local BM25 store contains, detected from it (offline); None if it isn't built."""
    from src.ingestion.bm25_store import load_bm25_index
    try:
        index = load_bm25_index()
    except FileNotFoundError:
        return None
    return describe_stores(index)


def _index_vector_count(name: str) -> int:
    """Vector count of an existing index (never creates one)."""
    from src.ingestion import pinecone_store
    try:
        return pinecone_store.index_vector_count(name)
    except LookupError as exc:
        raise SystemExit(f"{exc} (check PINECONE_INDEX_NAME in .env).") from exc


def _count_cached_queries(questions: list[str]) -> int:
    path = embedder.DEFAULT_EMBED_CACHE_PATH
    if not path.exists():
        return 0
    with open(path, "r", encoding="utf-8") as f:
        cache = json.load(f)
    return sum(1 for q in questions if embedder._cache_key(q, "search_query") in cache)


def load_phase_runs(phase_dir: Path) -> dict[str, list[tuple[dict, list[dict]]]]:
    """{config name: [(run metadata, question traces), ...]} for a saved phase folder.

    Only VALID runs: a stopped (RUNNING / INCOMPLETE) or INVALID run never
    enters a summary.
    """
    runs: dict[str, list[tuple[dict, list[dict]]]] = {}
    for path in sorted(Path(phase_dir).glob("*.jsonl")):
        meta, traces = read_trace(path, allow_truncated=True)
        if meta.get("status") == "VALID":
            runs.setdefault(meta["config"]["name"], []).append((meta, traces))
    return runs


def latest_phase_dir(phase: str, complete: bool = False, older_than: Path | None = None) -> Path | None:
    """Newest <phase>_* folder; with ``complete``, only one whose phase finished (has comparison.json);
    with ``older_than`` (a folder of the same phase), only one started before it."""
    dirs = sorted(p for p in RUNS_DIR.glob(f"{phase}_*")
                  if p.is_dir() and (not complete or (p / "comparison.json").exists())
                  and (older_than is None or p.name < older_than.name))
    return dirs[-1] if dirs else None


def baseline_dir(phase: str, phase_dir: Path) -> tuple[str | None, Path | None]:
    """(phase, folder) that ``phase_dir`` is compared with: the newest complete folder of the
    first baseline phase that has one (of its own phase: only one started before it)."""
    for candidate in BASELINE.get(phase, ()):
        found = latest_phase_dir(candidate, complete=True, older_than=phase_dir if candidate == phase else None)
        if found:
            return candidate, found
    return None, None


def plan_tasks(configs: list[str], hyde_runs: int, dataset: list[dict],
               phase_dir: Path | None = None) -> dict[str, list[tuple[Path | None, int]]]:
    """Runs still to do per config: [(trace file to resume, or None for a new run; questions left)].

    Without ``phase_dir`` every run is new. With one (resume), a config's VALID
    runs count as done, its unfinished runs (RUNNING / INCOMPLETE / INVALID)
    are continued, and new runs make up the rest.
    """
    existing: dict[str, list[tuple[Path, dict]]] = {}
    for path in sorted(Path(phase_dir).glob("*.jsonl")) if phase_dir else []:
        meta = read_trace_header(path)
        existing.setdefault(meta["config"]["name"], []).append((path, meta))
    tasks = {}
    for name in configs:
        runs = existing.get(name, [])
        n_valid = sum(1 for _, meta in runs if meta.get("status") == "VALID")
        needed = max(0, runs_for(name, hyde_runs) - n_valid)
        todo = []
        for path, meta in runs:
            if meta.get("status") != "VALID" and len(todo) < needed:
                finished = load_checkpoint(path)["finished"]
                todo.append((path, sum(1 for item in dataset if item.get("id") not in finished)))
        tasks[name] = todo + [(None, len(dataset))] * (needed - len(todo))
    return tasks


def report(current: dict[str, list[tuple[dict, list[dict]]]], labels: dict[str, list[str]],
           before: dict[str, list[tuple[dict, list[dict]]]] | None = None,
           supporting: dict[str, list[str]] | None = None,
           baseline: str = "before") -> tuple[dict, list[str], list[str]]:
    """Rescored summaries, the summary table (Hit@6 / Recall@6 / MRR@6 at work and passage
    level, plus MRR@15) and the per-question breakdowns (work, then passage) for a phase
    (and its baseline phase's runs, ``before``, labelled "<baseline>:<config>", if given)."""
    groups = ([(f"{baseline}:{name}", runs) for name, runs in before.items()] if before else []) \
        + list(current.items())
    scored = [(label, [(meta, rescore(meta, traces, labels, supporting=supporting)["summary"])
                       for meta, traces in runs]) for label, runs in groups]
    summaries = {label: [{**summary, "pipeline": meta["config"]["pipeline"]} for meta, summary in runs]
                 for label, runs in scored}
    columns = [(label, [traces for _, traces in runs]) for label, runs in groups]
    comparisons = [("rrf", "rerank")] if {"rrf", "rerank"} <= set(current) else []
    if before and "rerank" in before and "rerank" in current:
        comparisons.append((f"{baseline}:rerank", "rerank"))
    work = per_question_table(columns, labels, tuple(comparisons))
    tables = ["### Work level: rank of the first gold-work chunk", "", *work]
    if supporting:
        passage = per_question_table(columns, labels, tuple(comparisons), supporting=supporting)
        tables += ["", "### Passage level: rank of the first chunk on a supporting passage", "", *passage]
    return summaries, summary_table(scored), tables


def main():
    parser = argparse.ArgumentParser(description="Before/after retrieval comparison (dry run by default).")
    parser.add_argument("--phase", choices=list(PHASES), required=True)
    parser.add_argument("--hyde-runs", type=int, default=3, help="Runs per HyDE config (others run once).")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--run", action="store_true", help="Execute (default: offline dry run).")
    parser.add_argument("--resume", nargs="?", const="latest", default=None, metavar="DIR",
                        help="Continue a stopped phase in DIR (default: the newest <phase>_* folder). Finished "
                             "runs are kept; a stopped run continues from its last finished question.")
    args = parser.parse_args()

    if args.phase == "before":
        for flag in NEW_TEXT_FLAGS:
            setattr(settings, flag, False)
    configs = PHASES[args.phase]
    dataset = load_dataset(args.dataset)
    questions = [item["question"] for item in dataset]
    cached = _count_cached_queries(questions)

    resume_dir = None
    if args.resume:
        resume_dir = latest_phase_dir(args.phase) if args.resume == "latest" else Path(args.resume).resolve()
        if resume_dir is None or not resume_dir.is_dir():
            sys.exit(f"Nothing to resume: no {args.phase}_* folder"
                     + (f" at {args.resume}" if args.resume != "latest" else f" in {RUNS_DIR}") + ".")
        if not resume_dir.name.startswith(f"{args.phase}_"):
            sys.exit(f"{resume_dir} is not a '{args.phase}' phase folder.")
    tasks = plan_tasks(configs, args.hyde_runs, dataset, resume_dir)
    remaining = {name: sum(left for _, left in todo) for name, todo in tasks.items()} if resume_dir else None
    est = estimate_calls(configs, len(questions), cached, args.hyde_runs, remaining)
    budget = full_budget(len(questions), cached, args.hyde_runs)

    print(f"AyurKosha: Retrieval comparison, phase '{args.phase}'")
    print("=" * 60)
    print("Configs: " + ", ".join(f"{c} x{runs_for(c, args.hyde_runs)}" for c in configs)
          + f"  |  Questions: {len(questions)}  |  Index: {settings.pinecone_index_name}")
    print("Query settings: " + ", ".join(f"{f}={getattr(settings, f)}" for f in NEW_TEXT_FLAGS))
    stores = _local_stores()
    if stores is None:
        print("Stores: no local BM25 store found (run ingestion first).")
    else:
        print(f"Stores (detected from the data, recorded in each run header): {summary_line(stores)}")
        for problem in query_mismatches(stores, query_settings()):
            print(f"  MISMATCH: {problem}")
    if resume_dir:
        print(f"Resuming {resume_dir}:")
        for name in configs:
            todo = tasks[name] or [("done", 0)]
            for path, left in todo:
                what = ("all runs finished" if path == "done" else "new run" if path is None
                        else f"resume {path.name}")
                print(f"  {name:<12} {what} ({left} of {len(dataset)} questions left)")
    print(f"This phase{' (what is left)' if resume_dir else ''}: Cohere {est['cohere']['total']} {est['cohere']} | "
          f"Claude (Haiku) {est['claude_haiku']}")
    if args.phase in ("before", "after"):
        print(f"\nFull budget (Cohere calls): before {budget['before']} + re-ingest {budget['reingest']} + "
              f"after {budget['after']} = {budget['total']} of {TRIAL_CALLS_PER_MONTH}/month "
              f"-> margin {budget['margin']} ({budget['margin'] / TRIAL_CALLS_PER_MONTH:.0%}). "
              f"Claude: {budget['claude_haiku']} Haiku calls (HyDE).")
    if not args.run:
        print("\nDRY RUN: no API calls. Pass --run to execute.")
        return

    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    if stores is None:
        sys.exit("Aborting: no local BM25 store (data/cache/bm25_index.pkl); run ingestion first.")
    vectors = _index_vector_count(settings.pinecone_index_name)
    err = consistency_error(args.phase, vectors, stores["bm25_chunks"],
                            bool(stores["text_flags"]["contextual_chunk_headers"]))
    if err:
        sys.exit(f"Aborting: {err}")
    stores["pinecone"].update(vectors=vectors, matches_bm25_chunk_count=True)    # counts agree (checked above)
    mismatches = query_mismatches(stores, query_settings())
    if mismatches:
        sys.exit("Aborting: the queries would not run the way these stores were built: " + "; ".join(mismatches))

    phase_dir = resume_dir or RUNS_DIR / f"{args.phase}_{datetime.now():%Y%m%d_%H%M%S}"
    baseline, before_dir = baseline_dir(args.phase, phase_dir)
    resume_cmd = f"python scripts/run_comparison.py --phase {args.phase} --run --resume {phase_dir}"
    for round_no in range(max((len(todo) for todo in tasks.values()), default=0)):
        for name in configs:
            if round_no >= len(tasks[name]):
                continue
            try:
                payload = run_eval(dataset_path=args.dataset, output_dir=phase_dir, mode="retrieval",
                                   config_name=name, resume=tasks[name][round_no][0], **CONFIGS[name])
            except ResumeMismatch as exc:
                sys.exit(f"Aborting: {exc}")
            except (Exception, KeyboardInterrupt) as exc:
                sys.exit(f"Stopped during {name} ({type(exc).__name__}: {exc}). Finished questions are saved "
                         f"in {phase_dir}.\nContinue with: {resume_cmd}")
            print(f"round {round_no + 1} {name:<12} {payload['status']}  {payload['summary']['retrieval']}")
            if payload["status"] != "VALID":
                sys.exit(f"Aborting: {name} run {round_no + 1} is INVALID "
                         f"({payload['summary']['rerank_skips']} rerank skips). Traces so far: {phase_dir}\n"
                         f"Re-run just the skipped questions with: {resume_cmd}")

    runs = load_phase_runs(phase_dir)
    files: dict[str, list[str]] = {name: [] for name in configs}
    for path in sorted(phase_dir.glob("*.jsonl")):
        meta = read_trace_header(path)
        if meta.get("status") == "VALID" and meta["config"]["name"] in files:
            files[meta["config"]["name"]].append(str(path))
    labels, supporting = load_labels(args.dataset), load_gold_passages(args.dataset)
    before = load_phase_runs(before_dir) if before_dir else None
    summaries, summary_lines, table = report(runs, labels, before, supporting, baseline=baseline or "before")
    doc = [f"# Comparison: {args.phase}{' (with ' + before_dir.name + ')' if before_dir else ''}", "",
           "## Summary", "",
           "Rescored from the saved traces against the current labels; single run, "
           "or mean (min-max) over repeats.", "", *summary_lines, "",
           "## Per question: rank of the first gold hit", "", *table]
    print("\n" + "\n".join(doc))
    (phase_dir / "per_question.md").write_text("\n".join(doc) + "\n", encoding="utf-8")
    (phase_dir / "comparison.json").write_text(json.dumps(
        {"phase": args.phase, "index": settings.pinecone_index_name,
         "flags": {f: getattr(settings, f) for f in NEW_TEXT_FLAGS}, "stores": stores, "hyde_runs": args.hyde_runs,
         "labels_file": args.dataset, "before_dir": str(before_dir) if before_dir else None,
         "summaries": summaries, "trace_files": files}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved to {phase_dir}. Commit it so this run can always be rescored:")
    print(f"  git add {phase_dir.relative_to(PROJECT_ROOT).as_posix()}")


if __name__ == "__main__":
    main()
