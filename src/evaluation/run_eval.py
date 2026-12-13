"""
AyurKosha — Evaluation Suite Runner
Runs the eval dataset through the pipeline and saves timestamped results.

Three modes:
  - "retrieval"  : retrieval metrics only. No Anthropic calls — runs for free
                   even with a zero credit balance.
  - "generation" : generation metrics only (still retrieves to build context,
                   then calls Claude to generate — needs Anthropic credits).
  - "both"       : retrieval + generation metrics.

Retrieval for eval uses the raw question as the single variant (query
expansion / filter inference are skipped) so the measured retrieval quality
is reproducible and doesn't depend on paid calls. The optional LLM judge
(--judge) adds Claude-scored faithfulness/relevance/completeness.

Which ranked list retrieval metrics score is set by ``pipeline``:
  - "rrf"        : RRF-fused semantic + BM25, top rerank_first_pass_n (no rerank)
  - "rerank"     : Cohere-reranked top rerank_first_pass_n (default — the
                   historical eval definition)
  - "rerank_mmr" : the final top-k after MMR (what generation actually sees)
MMR only runs when it is scored or when generation needs context, so
retrieval-only "rrf"/"rerank" runs spend no MMR embed calls.

Every run also writes a retrieval trace (src/evaluation/traces.py): a JSONL
beside the JSON results, with the ranked candidates at each stage per
question, so the run can be rescored later against any label file
(scripts/rescore.py) without the index or stores it ran on.

Results and trace are saved after every question, and a run that stops on an
error (quota, network) is saved with status INCOMPLETE. ``resume`` continues
it from where it stopped, so finished questions never spend calls twice.

Each run also writes ``eval_<ts>_<config>.log`` beside its results
(src/evaluation/run_log.py): every warning, retry and skipped rerank, retries
that later succeeded, and a line per Cohere request and per question. The run
header lists the retrievers used and every question that skipped rerank, with
the reason (cap hit, timeout, rate limited, API error). ``retrievers`` can
leave one leg out (e.g. semantic only), and ``max_reranks`` caps the rerank
requests a run may send (retries count).

Build this in: Phase 6
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import settings
from src.context.builder import build_context
from src.context.parent_expand import expand_to_parents
from src.context.reorder import reorder_chunks
from src.evaluation import generation_metrics, retrieval_metrics, run_log, store_contents, traces
from src.evaluation.aggregate import aggregate
from src.ingestion import embedder
from src.ingestion.parent_store import load_parent_store
from src.reranking import cohere_rerank
from src.reranking.cohere_rerank import RerankSkip, rerank_with_retry
from src.reranking.mmr import mmr_rerank
from src.retrieval.fusion import reciprocal_rank_fusion
from src.retrieval.keyword import keyword_search
from src.query.hyde import generate_hypothetical_document
from src.retrieval.semantic import semantic_search
from src.utils.anthropic_errors import raise_if_account_error
from src.utils.redact import redact

logger = logging.getLogger(__name__)

PIPELINES = ("rrf", "rerank", "rerank_mmr")
RETRIEVERS = traces.RETRIEVERS

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = PROJECT_ROOT / "data" / "eval" / "eval_dataset.json"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "eval" / "eval_results"


def load_dataset(path: str | Path = DEFAULT_DATASET) -> list[dict[str, Any]]:
    """Load the eval dataset (a JSON list of question dicts)."""
    path = Path(path)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Eval dataset at {path} must be a JSON list.")
    return data


def _retrieve(
    question: str,
    k: int,
    parent_store,
    use_hyde: bool = False,
    pipeline: str = "rerank",
    need_context: bool = True,
    retrievers=traces.RETRIEVERS,
) -> dict[str, Any]:
    """Run retrieval for one question; return the scored list + generation context.

    Skips query expansion / filter inference (no Anthropic) — uses the raw
    question as the single variant, mirroring scripts/dry_run_query.py.
    With ``use_hyde``, also searches a HyDE passage (one cheap Claude call).
    ``pipeline`` picks the ranked list returned as ``scored`` (see module
    docstring); context is only assembled when ``need_context``. A retriever
    left out of ``retrievers`` isn't called; RRF over the one remaining list
    keeps its order.
    """
    variants = [question]
    hyde_passage = generate_hypothetical_document(question) if use_hyde else None
    semantic_results = semantic_search(
        variants, hyde_passages=[hyde_passage] if hyde_passage else None
    ) if "semantic" in retrievers else []
    keyword_results = keyword_search(variants) if "bm25" in retrievers else []
    fused = reciprocal_rank_fusion([semantic_results, keyword_results])
    if pipeline == "rrf":
        ranked, skip = fused[:settings.rerank_first_pass_n], False
    else:
        ranked, skip = rerank_with_retry(question, fused)

    diverse = None
    if pipeline == "rerank_mmr" or need_context:
        diverse = mmr_rerank(question, ranked, top_k=k)
    scored = diverse if pipeline == "rerank_mmr" else ranked
    stages = {"fused": fused}
    if pipeline != "rrf":
        stages["rerank"] = ranked
    if diverse is not None:
        stages["mmr"] = diverse
    scored_stage = {"rrf": "fused", "rerank": "rerank", "rerank_mmr": "mmr"}[pipeline]

    context_block, sources, ordered = "", [], []
    if need_context:
        ordered = reorder_chunks(expand_to_parents(diverse, parent_store))
        context_block, sources = build_context(ordered)
    return {
        "scored": scored,          # ranked list for recall/precision/mrr
        "scored_stage": scored_stage,
        "stages": stages,          # every ranked list, for the retrieval trace
        "hyde_passage": hyde_passage,
        "rerank_skipped": bool(skip),
        "rerank_skip": _skip_detail(skip),
        "context_block": context_block,
        "sources": sources,
        "final_passages": ordered,
    }


def _skip_detail(skip) -> dict[str, Any] | None:
    """{reason, attempts, error} for a skipped rerank; None if it ran."""
    if not skip:
        return None
    if isinstance(skip, RerankSkip):
        return skip.as_dict()
    return {"reason": "unknown", "attempts": None, "error": ""}


def evaluate_item(
    item: dict[str, Any],
    k: int,
    mode: str,
    judge: bool,
    parent_store,
    use_hyde: bool = False,
    pipeline: str = "rerank",
    config_name: str = "rerank",
    retrievers=traces.RETRIEVERS,
) -> dict[str, Any]:
    """Evaluate one dataset item and return its per-question result record.

    The record carries the retrieval trace under ``_trace``; run_eval moves it
    to the trace file.
    """
    question = item["question"]
    gold_works = item.get("gold_works", [])
    gold_answer = item.get("gold_answer", "")

    retrieved = _retrieve(question, k, parent_store, use_hyde=use_hyde, pipeline=pipeline,
                          need_context=mode in ("generation", "both"), retrievers=retrievers)
    record: dict[str, Any] = {
        "id": item.get("id"),
        "question": question,
        "category": item.get("category"),
        "difficulty": item.get("difficulty"),
        "rerank_skipped": retrieved["rerank_skipped"],
        "_trace": traces.question_trace(item, config_name, retrieved),
    }
    if retrieved["rerank_skipped"]:
        record["rerank_skip"] = retrieved.get("rerank_skip") or _skip_detail(True)
        logger.warning("%s: rerank skipped (%s, %s request(s) sent): scored on the unranked list.",
                       item.get("id"), record["rerank_skip"]["reason"], record["rerank_skip"]["attempts"])

    if mode in ("retrieval", "both"):
        record["retrieval"] = retrieval_metrics.score_retrieval(
            retrieved["scored"], gold_works, k
        )
        passage = retrieval_metrics.score_passages(retrieved["scored"], item.get("gold_passages") or [], k)
        if passage is not None:
            record["passage"] = passage

    if mode in ("generation", "both"):
        from src.generation.generator import generate_answer
        from src.generation.citation_verify import enforce_cited_body, verify_citations

        try:
            raw_answer = generate_answer(question, retrieved["context_block"])
            verified = verify_citations(raw_answer, retrieved["sources"])
            grounded = enforce_cited_body(
                verified["answer"], [c.get("text", "") for c in retrieved["final_passages"]])
            answer = grounded["answer"]
            gen = generation_metrics.score_generation(
                answer, question, retrieved["context_block"], retrieved["sources"]
            )
            gen["uncited_moved"] = len(grounded["moved_to_guidance"])
            gen["uncited_removed"] = len(grounded["removed_uncited"])
            gen["uncited_cited_by_match"] = len(grounded["cited_by_match"])
            gen["ok"] = True
            record["answer"] = answer
        except Exception as exc:  # noqa: BLE001: a one-question failure
            # Out of credits / billing / bad key stops the run: every later
            # question would spend a rerank and then fail here too.
            raise_if_account_error(exc, "generation")
            logger.warning("Generation failed for %s (%s).", item.get("id"), exc)
            gen = {"ok": False, "error": redact(str(exc))}
        record["generation"] = gen

        if judge and gen.get("ok"):
            from src.evaluation.llm_judge import judge_answer
            record["judge"] = judge_answer(question, record["answer"], gold_answer)

    return record


def _results_path(output_dir: str | Path, config_name: str) -> Path:
    """Unused timestamped path ``eval_<stamp>_<config>.json`` in ``output_dir``."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"eval_{datetime.now():%Y%m%d_%H%M%S}_{config_name}"
    path, n = output_dir / f"{stem}.json", 2
    while path.exists() or path.with_suffix(".jsonl").exists():
        path, n = output_dir / f"{stem}_{n}.json", n + 1
    return path


def _save_results(payload: dict[str, Any], path: Path) -> Path:
    """Write the results payload to ``path``. Atomic: a crash mid-write keeps the old file."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return path


# ── incremental saving and resume ─────────────────────────────────────

class ResumeMismatch(ValueError):
    """A saved run can't be continued with the current config or setup (raised before any API call)."""


def _unfinished_reason(record: dict[str, Any], mode: str, judge: bool) -> str | None:
    """Why a saved question must be re-run on resume, or None if it's finished.

    Finished means every step its mode asks for succeeded: rerank wasn't
    skipped, the answer was generated, and the judge scored it.
    """
    if record.get("rerank_skipped"):
        return "rerank skipped"
    if mode in ("generation", "both"):
        if not (record.get("generation") or {}).get("ok"):
            return "generation failed"
        if judge and not (record.get("judge") or {}).get("ok"):
            return "judge failed"
    return None


def load_checkpoint(path: str | Path) -> dict[str, Any]:
    """A saved run's state, from its results JSON or its trace JSONL (either path).

    Returns {"results_path", "meta", "payload", "finished", "redo"}:
    ``finished`` maps question id to (record, trace) for each question a
    resume keeps; ``redo`` maps the ids it re-runs to the reason. A question
    is kept only if both files have it, so a run killed between the two
    writes stays consistent.
    """
    path = Path(path)
    results_path, trace_path = path.with_suffix(".json"), path.with_suffix(".jsonl")
    for p in (results_path, trace_path):
        if not p.exists():
            raise FileNotFoundError(f"Can't resume: {p} not found.")
    with open(results_path, encoding="utf-8") as f:
        payload = json.load(f)
    meta, question_traces = traces.read_trace(trace_path, allow_truncated=True)
    config = meta.get("config") or {}
    by_id = {t["id"]: t for t in question_traces}
    finished, redo = {}, {}
    for record in payload.get("results", []):
        qid = record.get("id")
        reason = _unfinished_reason(record, config.get("mode", "retrieval"), config.get("judge", False))
        if qid not in by_id:
            reason = "no trace line"
        if reason:
            redo[qid] = reason
        else:
            finished[qid] = (record, by_id[qid])
    return {"results_path": results_path, "meta": meta, "payload": payload, "finished": finished, "redo": redo}


def describe_run_stores() -> dict[str, Any]:
    """What the stores this run reads contain, detected from them (store_contents).

    Reads the local BM25 store the keyword retriever uses and asks Pinecone
    for its vector count; if Pinecone can't answer, that is recorded and the
    run goes on.
    """
    from src.ingestion import pinecone_store
    from src.retrieval import keyword

    vectors, error = None, None
    try:
        vectors = pinecone_store.index_vector_count()
    except Exception as exc:  # noqa: BLE001: the count is a label, not a requirement
        error = redact(f"{type(exc).__name__}: {exc}")
        logger.warning("Couldn't read the Pinecone vector count (%s); recording it as unknown.", error)
    return store_contents.describe_stores(keyword._get_index(), pinecone_vectors=vectors, pinecone_error=error)


def resume_mismatches(meta: dict[str, Any], config: dict[str, Any], dataset_path: str | Path,
                      stores: dict[str, Any] | None = None, retrievers=None) -> list[str]:
    """Why a saved run can't be continued with this config and setup ([] if it can).

    The labels, index, query settings, retrieval params and (when the header
    recorded them) the stores' contents must all match the run header, so
    both halves of a resumed run measure the same thing.
    """
    problems = []
    saved = meta.get("config") or {}
    for key, now in config.items():
        if saved.get(key) != now:
            problems.append(f"{key} is {saved.get(key)!r} in the run but {now!r} now")
    if meta.get("labels_sha256") != traces.labels_sha256(dataset_path):
        problems.append(f"the labels file {dataset_path} changed since the run started")
    if retrievers is not None and traces.header_retrievers(meta) != traces.normalize_retrievers(retrievers):
        problems.append(f"retrievers are {traces.header_retrievers(meta)} in the run but "
                        f"{traces.normalize_retrievers(retrievers)} now")
    if meta.get("index") != settings.pinecone_index_name:
        problems.append(f"index is {meta.get('index')!r} in the run but {settings.pinecone_index_name!r} now")
    # Headers written before query_settings existed kept the same keys under text_flags.
    recorded_query = meta.get("query_settings") or meta.get("text_flags") or {}
    for section, recorded, now in (("query", recorded_query, store_contents.query_settings()),
                                   ("retrieval", meta.get("retrieval_params") or {}, traces.retrieval_params())):
        problems += [f"{key} is {recorded.get(key)!r} in the run but {value!r} now"
                     for key, value in now.items() if recorded.get(key) != value]
    if meta.get("stores") and stores is not None:
        was, now = store_contents.stores_fingerprint(meta["stores"]), store_contents.stores_fingerprint(stores)
        changed = [key for key in was if was[key] != now[key] and not (
            key == "pinecone_vectors" and None in (was[key], now[key]))]
        if changed:
            problems.append("the stores changed since the run started (" + ", ".join(changed) + ")")
    return problems


def resume_settings(path: str | Path) -> dict[str, Any]:
    """run_eval keyword arguments that continue the saved run at ``path``."""
    meta = traces.read_trace_header(Path(path).with_suffix(".jsonl"))
    c = meta["config"]
    return {"dataset_path": meta["labels_file"], "mode": c["mode"], "judge": c["judge"], "k": c["k"],
            "use_hyde": c["use_hyde"], "pipeline": c["pipeline"], "config_name": c["name"], "resume": path,
            "retrievers": traces.header_retrievers(meta)}


def _run_status(n_done: int, n_questions: int, rerank_skips: int) -> str:
    if n_done < n_questions:
        return "INCOMPLETE"
    return "INVALID" if rerank_skips else "VALID"


class _RunFiles:
    """One run's results JSON + trace JSONL, kept current as questions finish.

    ``done`` maps a question's dataset position to its (record, trace).
    """

    def __init__(self, path: Path, config: dict[str, Any], dataset_path: str | Path,
                 n_questions: int, started: str, resumed_at: list[str], stores: dict[str, Any] | None,
                 retrievers: list[str], earlier_skips: list[dict[str, Any]] | None = None,
                 earlier_resolved: list[dict[str, Any]] | None = None):
        self.path, self.trace_path = path, path.with_suffix(".jsonl")
        self.log_path = path.with_suffix(".log")
        self.config, self.dataset_path, self.n_questions = config, dataset_path, n_questions
        self.started, self.resumed_at, self.stores = started, resumed_at, stores
        self.retrievers = retrievers
        self.earlier_skips, self.earlier_resolved = earlier_skips or [], earlier_resolved or []

    def skips(self, records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """(questions skipped now, earlier skips a resume has since fixed).

        A skip from before this resume stays listed until its question is re-run.
        """
        by_id = {r.get("id"): r for r in records}
        now = [{"id": r.get("id"), **(r.get("rerank_skip") or _skip_detail(True))}
               for r in records if r.get("rerank_skipped")]
        pending = [e for e in self.earlier_skips if e.get("id") not in by_id]
        fixed = [dict(e, resolved_at=self.resumed_at[-1]) for e in self.earlier_skips
                 if e.get("id") in by_id and not by_id[e["id"]].get("rerank_skipped")]
        return now + pending, self.earlier_resolved + fixed

    def payload(self, done: dict[int, tuple], status: str, error: BaseException | None = None) -> dict[str, Any]:
        records = [done[i][0] for i in sorted(done)]
        c = self.config
        payload = {
            "status": status,
            "timestamp": self.started,
            "config_name": c["name"],
            "mode": c["mode"],
            "pipeline": c["pipeline"],
            "k": c["k"],
            "judge": c["judge"],
            "hyde": c["use_hyde"],
            "dataset_size": self.n_questions,
            "completed": len(records),
            "retrievers": self.retrievers,
            "summary": aggregate(records),
            "results": records,
            "trace_file": str(self.trace_path),
            "log_file": str(self.log_path),
            "saved_to": str(self.path),
        }
        if self.resumed_at:
            payload["resumed_at"] = self.resumed_at
        if error is not None:
            payload["error"] = redact(f"{type(error).__name__}: {error}")
        return payload

    def write_all(self, done: dict[int, tuple], status: str | None = None,
                  error: BaseException | None = None) -> dict[str, Any]:
        """Rewrite both files; the trace header carries the status and summary.

        ``status`` defaults to the final one (VALID / INVALID / INCOMPLETE).
        """
        records = [done[i][0] for i in sorted(done)]
        status = status or _run_status(len(records), self.n_questions,
                                       sum(1 for r in records if r.get("rerank_skipped")))
        payload = self.payload(done, status, error)
        skipped, resolved = self.skips(records)
        meta = traces.run_metadata(self.config, self.dataset_path, self.n_questions, status, payload["summary"],
                                   timestamp=self.started, completed=len(records), resumed_at=self.resumed_at,
                                   stores=self.stores, retrievers=self.retrievers, rerank_skipped=skipped,
                                   rerank_skips_resolved=resolved)
        traces.write_trace(self.trace_path, meta, [done[i][1] for i in sorted(done)])
        _save_results(payload, self.path)
        return payload

    def add(self, done: dict[int, tuple], position: int, record: dict[str, Any], trace: dict[str, Any]) -> None:
        """Record one finished question: append its trace line, then rewrite the results."""
        done[position] = (record, trace)
        traces.append_trace(self.trace_path, trace)
        _save_results(self.payload(done, "RUNNING"), self.path)


def run_eval(
    dataset_path: str | Path = DEFAULT_DATASET,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    mode: str = "both",
    judge: bool = False,
    k: int | None = None,
    use_hyde: bool = False,
    embed_cache: bool = True,
    pipeline: str = "rerank",
    config_name: str | None = None,
    resume: str | Path | None = None,
    retrievers=traces.RETRIEVERS,
    max_reranks: int | None = None,
) -> dict[str, Any]:
    """Run the evaluation suite and save timestamped results + retrieval trace.

    ``config_name`` labels the run in file names and traces (default: the
    pipeline, plus "+hyde").

    With ``embed_cache`` (default), Cohere embeddings are served from / saved
    to data/cache/embedding_cache.json, so reruns over the same questions
    don't spend embed calls (HyDE passages differ per run and still miss).

    Both files are saved as the run goes: after each question its trace line
    is appended and the results JSON rewritten (status RUNNING). If the run
    stops on an error (e.g. Cohere quota exhausted), the files are finalized
    with status INCOMPLETE and the error is re-raised. A log file beside them
    keeps every warning, retry and skipped rerank (run_log).

    ``retrievers`` picks the legs fused (default semantic and bm25; HyDE needs
    semantic). ``max_reranks`` caps the rerank requests this call may send,
    retries included; questions after the cap skip rerank with reason "cap hit".

    ``resume`` (a saved run's .json or .jsonl) continues that run in place:
    finished questions are kept, and the rest run, i.e. those never reached
    and those that didn't finish (rerank skipped, generation or judge
    failed). The config, retrievers, labels file, index, text flags and
    retrieval params must match the saved run, or it raises ResumeMismatch
    (a ValueError) before any API call.

    A run where any question fell back to unranked results (rerank skipped)
    is marked ``"status": "INVALID"``: its retrieval metrics don't reflect the
    real pipeline. The header lists those questions and why.

    Returns the summary payload (also written to ``output_dir``).
    """
    if pipeline not in PIPELINES:
        raise ValueError(f"pipeline must be one of {PIPELINES}, got {pipeline!r}")
    retrievers = traces.normalize_retrievers(retrievers)
    if use_hyde and "semantic" not in retrievers:
        raise ValueError("HyDE needs the semantic retriever: the HyDE passage is searched semantically.")
    if max_reranks is not None and max_reranks < 0:
        raise ValueError(f"max_reranks must be >= 0, got {max_reranks}")
    k = k or settings.top_k_final
    config_name = config_name or pipeline + ("+hyde" if use_hyde else "")
    config = {"name": config_name, "pipeline": pipeline, "use_hyde": use_hyde, "mode": mode, "k": k, "judge": judge}
    dataset = load_dataset(dataset_path)
    now = datetime.now().isoformat(timespec="seconds")

    stores = describe_run_stores()
    done: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {}
    if resume:
        state = load_checkpoint(resume)
        problems = resume_mismatches(state["meta"], config, dataset_path, stores, retrievers=retrievers)
        if problems:
            raise ResumeMismatch(f"Can't resume {state['results_path'].name}: " + "; ".join(problems))
        ids = [item.get("id") for item in dataset]
        if None in ids or len(set(ids)) != len(ids):
            raise ResumeMismatch("Resume needs a unique 'id' on every question in the dataset.")
        done = {i: state["finished"][qid] for i, qid in enumerate(ids) if qid in state["finished"]}
        meta = state["meta"]
        earlier_skips = meta.get("rerank_skipped_questions")
        if earlier_skips is None:               # a header from before skips were recorded
            earlier_skips = [{"id": r.get("id"), **_skip_detail(True)}
                             for r in state["payload"].get("results", []) if r.get("rerank_skipped")]
        # Keep the header's own record of the stores (checked unchanged above); a
        # header from before stores were recorded stays without one.
        files = _RunFiles(state["results_path"], config, dataset_path, len(dataset),
                          started=meta.get("timestamp") or now, resumed_at=[*meta.get("resumed_at", []), now],
                          stores=meta.get("stores"), retrievers=retrievers, earlier_skips=earlier_skips,
                          earlier_resolved=meta.get("rerank_skips_resolved"))
    else:
        files = _RunFiles(_results_path(output_dir, config_name), config, dataset_path, len(dataset),
                          started=now, resumed_at=[], stores=stores, retrievers=retrievers)

    with run_log.capture(files.log_path):
        logger.info("Run %s: %s (config %s, pipeline %s, retrievers %s, rerank cap %s).",
                    "resumed" if resume else "started", files.path.name, config_name, pipeline,
                    "+".join(retrievers), "none" if max_reranks is None else max_reranks)
        if resume:
            logger.info("Resuming %s: %d of %d questions finished; running %d (%s).",
                        files.path.name, len(done), len(dataset), len(dataset) - len(done),
                        ", ".join(f"{qid}: {why}" for qid, why in state["redo"].items()) or "none redone")
        for problem in store_contents.query_mismatches(stores, store_contents.query_settings()):
            logger.warning("Stores and query settings disagree: %s.", problem)
        todo = [i for i in range(len(dataset)) if i not in done]

        logger.info("Evaluating %d questions (mode=%s, pipeline=%s, k=%d, judge=%s, hyde=%s).",
                    len(todo), mode, pipeline, k, judge, use_hyde)
        files.write_all(done, status="RUNNING")      # header first; drops stale lines on resume
        parent_store = load_parent_store() if todo else None
        if embed_cache:
            embedder.enable_embedding_cache()
        cohere_rerank.set_call_cap(max_reranks)
        error: BaseException | None = None
        try:
            for n, i in enumerate(todo, start=1):
                logger.info("Question %s (%d of %d this session).", dataset[i].get("id"), n, len(todo))
                record = evaluate_item(dataset[i], k, mode, judge, parent_store, use_hyde=use_hyde,
                                       pipeline=pipeline, config_name=config_name, retrievers=retrievers)
                files.add(done, i, record, record.pop("_trace"))
        except BaseException as exc:  # incl. KeyboardInterrupt: save what finished, then re-raise
            error = exc
            raise
        finally:
            sent = cohere_rerank.calls_sent()
            cohere_rerank.set_call_cap(None)
            try:
                payload = files.write_all(done, error=error)
            finally:
                if embed_cache:
                    embedder.save_embedding_cache()
                    embedder.disable_embedding_cache()
            logger.info("Rerank requests sent this session: %d.", sent)
            if error is not None:
                logger.error("Run stopped after %d of %d questions (%s: %s); the finished ones are saved in %s.",
                             len(done), len(dataset), type(error).__name__, error, files.path)
                if hasattr(error, "add_note"):      # shown under the traceback
                    error.add_note(f"Finished questions are saved in {files.path}. "
                                   f"Continue with: python scripts/run_eval.py --resume {files.path}")

        if payload["summary"]["rerank_skips"]:
            logger.warning("%d/%d question(s) skipped rerank; run is INVALID (%s).",
                           payload["summary"]["rerank_skips"], len(dataset),
                           ", ".join(f"{r['id']}: {(r.get('rerank_skip') or {}).get('reason', 'unknown')}"
                                     for r in payload["results"] if r.get("rerank_skipped")))
        logger.info("Saved eval results to %s (trace %s, log %s)", files.path, files.trace_path.name,
                    files.log_path.name)
    return payload
