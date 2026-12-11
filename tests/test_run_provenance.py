"""Tests for what a run records about itself: the retrievers it fused, every
question that skipped rerank and why, and the per-run log file
(src/evaluation/run_eval.py, run_log.py, traces.py; scripts/run_eval.py).

Retrieval is faked and the real rerank_with_retry runs against a fake Cohere
client, so retries, skips and the call cap go through the code the eval uses.
No API calls.

Run: python -m pytest tests/test_run_provenance.py
"""

import importlib.util
import io
import json
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from config.settings import settings
from src.evaluation import run_eval as re_mod
from src.evaluation import traces
from src.evaluation.traces import read_trace
from src.reranking import cohere_rerank as cr

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = [{"chunk_id": f"api_{i}", "score": 1.0 - i / 10, "text": f"text {i}", "parent_id": f"api_{i}_P",
           "metadata": {"source": "api_all_volume.pdf", "text_name": None, "page": 40 + i}} for i in range(3)]
DATASET = [{"id": f"q{i}", "question": f"question {i}", "gold_works": ["api"],
            "gold_passages": ["api_all_volume_pdf_40_P0"]} for i in range(1, 5)]


def _rate_limit():
    return RuntimeError("status_code: 429, Trial key limited to 10 API calls / minute")


class FakeCohere:
    """Rerank client: raises the errors queued for a question, else returns the input order."""

    def __init__(self):
        self.errors: dict[str, list[BaseException]] = {}
        self.calls: list[str] = []

    def rerank(self, query, documents, top_n, model):
        self.calls.append(query)
        queued = self.errors.get(query)
        if queued:
            raise queued.pop(0)
        return SimpleNamespace(results=[SimpleNamespace(index=i, relevance_score=1.0 - i / 10)
                                        for i in range(min(top_n, len(documents)))])


@pytest.fixture
def run(monkeypatch, tmp_path):
    client = FakeCohere()
    calls = {"semantic": 0, "bm25": 0}

    def semantic(v, hyde_passages=None):
        calls["semantic"] += 1
        return [dict(c, retriever="semantic") for c in CHUNKS]

    def keyword(v):
        calls["bm25"] += 1
        return [dict(CHUNKS[0], retriever="keyword")]

    monkeypatch.setattr(re_mod, "semantic_search", semantic)
    monkeypatch.setattr(re_mod, "keyword_search", keyword)
    monkeypatch.setattr(re_mod, "load_parent_store", lambda: None)
    monkeypatch.setattr(re_mod.embedder, "enable_embedding_cache", lambda *a: None)
    monkeypatch.setattr(re_mod.embedder, "save_embedding_cache", lambda: None)
    monkeypatch.setattr(cr, "_get_client", lambda: client)
    monkeypatch.setattr(cr.time, "sleep", lambda s: None)
    monkeypatch.setattr(cr, "_last_call_at", None)
    monkeypatch.setattr(settings, "cohere_rerank_calls_per_min", 0)
    monkeypatch.setattr(settings, "rerank_max_retries", 3)
    dataset = tmp_path / "labels.json"
    dataset.write_text(json.dumps(DATASET), encoding="utf-8")

    def go(**kw):
        kw.setdefault("mode", "retrieval")
        kw.setdefault("pipeline", "rerank")
        return re_mod.run_eval(dataset, tmp_path / "out", k=2, **kw)

    go.client, go.calls, go.dataset = client, calls, dataset
    return go


def _header(payload):
    return read_trace(payload["trace_file"])


# ── retrievers ────────────────────────────────────────────────────────

def test_header_records_both_retrievers_by_default(run):
    payload = run()
    meta, qtraces = _header(payload)
    assert meta["retrievers"] == payload["retrievers"] == ["semantic", "bm25"]
    assert traces.observed_retrievers(qtraces) == ["semantic", "bm25"]
    assert meta["rerank_skipped_questions"] == [] and "rerank_skips_resolved" not in meta


def test_a_left_out_retriever_is_not_called_and_the_header_says_so(run):
    payload = run(retrievers=["semantic"])
    meta, qtraces = _header(payload)
    assert run.calls == {"semantic": 4, "bm25": 0}
    assert meta["retrievers"] == ["semantic"] == traces.observed_retrievers(qtraces)


def test_bad_retriever_choices_fail_before_any_call(run):
    with pytest.raises(ValueError, match="retrievers"):
        run(retrievers=["dense"])
    with pytest.raises(ValueError, match="HyDE needs the semantic retriever"):
        run(retrievers=["bm25"], use_hyde=True)
    assert run.client.calls == []


def test_resume_refuses_other_retrievers(run):
    run.client.errors["question 2"] = [ValueError("bad request")]
    payload = run(retrievers=["semantic"])
    with pytest.raises(re_mod.ResumeMismatch, match=r"retrievers are \['semantic'\] in the run"):
        run(resume=payload["saved_to"])                    # default is both
    assert re_mod.resume_settings(payload["saved_to"])["retrievers"] == ["semantic"]


def test_old_headers_without_the_field_mean_both():
    assert traces.header_retrievers({"type": "run"}) == ["semantic", "bm25"]
    assert traces.normalize_retrievers(["bm25", "semantic"]) == ["semantic", "bm25"]


# ── rerank skips in the header ────────────────────────────────────────

def test_a_skip_is_recorded_with_its_reason(run):
    run.client.errors["question 2"] = [ValueError("bad request")]
    payload = run()
    meta, qtraces = _header(payload)
    assert payload["status"] == meta["status"] == "INVALID"
    assert meta["rerank_skipped_questions"] == [
        {"id": "q2", "reason": "API error", "attempts": 1, "error": "ValueError: bad request"}]
    record = next(r for r in payload["results"] if r["id"] == "q2")
    assert record["rerank_skipped"] is True and record["rerank_skip"]["reason"] == "API error"
    assert next(t for t in qtraces if t["id"] == "q2")["rerank_skip"]["reason"] == "API error"
    assert "rerank_skip" not in next(t for t in qtraces if t["id"] == "q1")


def test_cap_hit_skips_and_a_resume_records_them_as_resolved(run):
    payload = run(max_reranks=2)
    meta, _ = _header(payload)
    assert run.client.calls == ["question 1", "question 2"]
    assert [(s["id"], s["reason"], s["attempts"]) for s in meta["rerank_skipped_questions"]] == [
        ("q3", "cap hit", 0), ("q4", "cap hit", 0)]

    resumed = run(resume=payload["saved_to"])
    meta, _ = _header(resumed)
    assert resumed["status"] == "VALID" and meta["rerank_skipped_questions"] == []
    resolved = meta["rerank_skips_resolved"]
    assert [(s["id"], s["reason"]) for s in resolved] == [("q3", "cap hit"), ("q4", "cap hit")]
    assert {s["resolved_at"] for s in resolved} == {meta["resumed_at"][-1]}
    assert cr._call_cap is None                             # the cap ends with the run


def test_a_skip_not_yet_re_run_stays_listed(run):
    payload = run(max_reranks=2)
    run.client.errors["question 3"] = [KeyboardInterrupt()]
    with pytest.raises(KeyboardInterrupt):
        run(resume=payload["saved_to"])
    meta, _ = _header({"trace_file": payload["trace_file"]})
    assert meta["status"] == "INCOMPLETE"
    assert [s["id"] for s in meta["rerank_skipped_questions"]] == ["q3", "q4"]


def test_resuming_an_old_run_without_skip_records(run):
    run.client.errors["question 2"] = [ValueError("bad request")]
    payload = run()
    path = Path(payload["trace_file"])
    traces.rewrite_header(path, {})                         # sanity: a no-op rewrite keeps the file
    lines = path.read_text(encoding="utf-8").splitlines()
    old = json.loads(lines[0])
    for key in ("rerank_skipped_questions", "retrievers"):
        old.pop(key)
    path.write_text("\n".join([json.dumps(old), *lines[1:]]) + "\n", encoding="utf-8")
    resumed = run(resume=payload["saved_to"])
    meta, _ = _header(resumed)
    assert meta["retrievers"] == ["semantic", "bm25"]
    assert [(s["id"], s["reason"]) for s in meta["rerank_skips_resolved"]] == [("q2", "unknown")]


# ── the run log ───────────────────────────────────────────────────────

def test_log_has_retries_successes_skips_and_questions(run):
    run.client.errors["question 1"] = [_rate_limit()]
    run.client.errors["question 2"] = [ValueError("bad request")]
    payload = run()
    log = Path(payload["log_file"])
    assert log == Path(payload["saved_to"]).with_suffix(".log")
    text = log.read_text(encoding="utf-8")
    for line in ("Run started", "Question q1 (1 of 4", "rate-limited (attempt 1/4)", "succeeded on attempt 2/4",
                 "Rerank SKIPPED: Cohere rerank failed after 1 attempt(s) (API error: bad request)",
                 "q2: rerank skipped (API error, 1 request(s) sent)", "Rerank requests sent this session: 5",
                 "skipped rerank; run is INVALID (q2: API error)"):
        assert line in text, line
    assert "Cohere rerank: 3 candidates -> top 3" in text   # one line per request that worked


def test_resume_appends_to_the_same_log(run):
    payload = run(max_reranks=1)
    first = Path(payload["log_file"]).read_text(encoding="utf-8")
    assert "cap of 1 rerank call(s) is reached" in first
    run(resume=payload["saved_to"])
    text = Path(payload["log_file"]).read_text(encoding="utf-8")
    assert text.startswith(first) and "Run resumed" in text
    assert len(list(Path(payload["saved_to"]).parent.glob("*.log"))) == 1


def test_console_shows_what_it_did_before(run):
    stream = io.StringIO()
    console = logging.StreamHandler(stream)
    root, src = logging.getLogger(), logging.getLogger("src")
    root.addHandler(console)
    old_root, old_src = root.level, src.level
    root.setLevel(logging.WARNING)
    try:
        run.client.errors["question 2"] = [ValueError("bad request")]
        run()
    finally:
        root.removeHandler(console)
        root.setLevel(old_root)
    shown = stream.getvalue()
    assert "Rerank SKIPPED" in shown                         # warnings still reach the console
    assert "Question q1" not in shown and "Cohere rerank: 3 candidates" not in shown
    assert src.level == old_src and not console.filters      # levels and filters put back


def test_warnings_from_other_libraries_are_logged(run, monkeypatch):
    def noisy(v):
        logging.getLogger("urllib3.connectionpool").warning("Retrying after connection broken")
        return []
    monkeypatch.setattr(re_mod, "keyword_search", noisy)
    payload = run()
    assert "urllib3.connectionpool: Retrying after connection broken" in Path(payload["log_file"]).read_text()


# ── backfill helpers ──────────────────────────────────────────────────

def test_observed_retrievers_reads_the_fused_tags():
    qtraces = [{"stages": {"fused": [{"retrievers": ["keyword"]}]}},
               {"stages": {"fused": [{"retrievers": ["keyword"]}, {"retrievers": None}]}}]
    assert traces.observed_retrievers(qtraces) == ["bm25"]


def test_rewrite_header_keeps_every_other_line(tmp_path):
    path = tmp_path / "run.jsonl"
    body = '{"type": "question", "id": "q1", "text": "Śodhana"}\n{"type": "question", "id": "q2"}\n'
    path.write_text(json.dumps({"type": "run", "config": {}, "index": "x"}) + "\n" + body, encoding="utf-8")
    new = traces.rewrite_header(path, {"retrievers": ["semantic"]}, after="config")
    assert list(new) == ["type", "config", "retrievers", "index"]
    head, rest = path.read_text(encoding="utf-8").split("\n", 1)
    assert json.loads(head) == new and rest == body


# ── CLI ───────────────────────────────────────────────────────────────

def _cli():
    spec = importlib.util.spec_from_file_location("run_eval_cli", ROOT / "scripts" / "run_eval.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cli_passes_retrievers_and_the_cap(monkeypatch):
    cli, calls = _cli(), []

    def fake_run_eval(**kw):
        calls.append(kw)
        return {"summary": {"rerank_skips": 0, "n_questions": 1}, "saved_to": "x.json", "status": "VALID"}
    monkeypatch.setattr(cli, "run_eval", fake_run_eval)
    cli.main(["--retrieval-only", "--retrievers", "semantic", "--max-reranks", "30"])
    assert calls[0]["retrievers"] == ["semantic"] and calls[0]["max_reranks"] == 30
    cli.main(["--retrieval-only"])
    assert calls[1]["retrievers"] == ["semantic", "bm25"] and calls[1]["max_reranks"] is None


def test_cli_resume_rejects_retrievers(run, capsys):
    payload = run(max_reranks=1)
    with pytest.raises(SystemExit):
        _cli().main(["--resume", payload["saved_to"], "--retrievers", "bm25"])
    assert "--retrievers" in capsys.readouterr().err


# ── secrets never reach the run's files ───────────────────────────────

def test_a_key_in_an_error_message_is_redacted_everywhere_the_run_writes(run, monkeypatch):
    fake_key = "Fk3" + "Q" * 18 + "z" * 18 + "9"                  # Cohere-shaped, assembled at runtime
    monkeypatch.setattr(settings, "cohere_api_key", fake_key)
    run.client.errors["question 1"] = [_rate_limit()]
    run.client.errors["question 2"] = [ValueError(f"status_code: 401, invalid api token {fake_key}, "
                                                  f"request headers {{'Authorization': 'Bearer {fake_key}'}}")]
    payload = run()
    files = [Path(payload["log_file"]), Path(payload["trace_file"]), Path(payload["saved_to"])]
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert fake_key not in text, f.name
        assert "[REDACTED]" in text, f.name
    meta, _ = _header(payload)
    assert meta["rerank_skipped_questions"][0]["error"] == (
        "ValueError: status_code: 401, invalid api token [REDACTED], "
        "request headers {'Authorization': 'Bearer [REDACTED]'}")
