"""Tests for incremental saving and resume of eval runs (src/evaluation/run_eval.py,
scripts/run_eval.py --resume, scripts/run_comparison.py --resume).

The retrieval stack is faked (no Cohere / Pinecone / Claude): the fake reranker
records which questions it was asked about and raises queued errors, so a crash
partway through a run and the resume after it can be checked end to end.

Run: python -m pytest tests/test_eval_resume.py
"""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from config.settings import settings
from src.evaluation import run_eval as re_mod
from src.evaluation.traces import read_trace
from src.ingestion.bm25_store import BUILD_FLAGS
from src.ingestion.embedder import CohereQuotaExhausted
from src.utils.anthropic_errors import AnthropicAccountError
from tests.conftest import FAKE_STORES

ROOT = Path(__file__).resolve().parents[1]

CHUNKS = [{"chunk_id": f"api_{i}", "score": 1.0 - i / 10, "text": f"text {i}", "parent_id": f"api_{i}_P",
           "metadata": {"source": "api_all_volume.pdf", "text_name": None, "page": 40 + i}} for i in range(3)]
DATASET = [{"id": f"q{i}", "question": f"question {i}", "gold_works": ["api"],
            "gold_passages": ["api_all_volume_pdf_40_P0"]} for i in range(1, 5)]


def _load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeStack:
    """Faked retrieval. ``fail`` / ``skip`` pick questions to raise on (once) or to skip rerank for."""

    def __init__(self):
        self.reranked: list[str] = []
        self.fail: dict[str, BaseException] = {}
        self.skip: set[str] = set()
        self.on_rerank = None
        self.cache_saves = 0

    def rerank(self, question, results):
        if self.on_rerank:
            self.on_rerank(question)
        if question in self.fail:
            raise self.fail.pop(question)
        self.reranked.append(question)
        if question in self.skip:
            return results[:15], True
        return [dict(r, rerank_score=1.0 - i / 10) for i, r in enumerate(results)][:15], False


@pytest.fixture
def stack(monkeypatch, tmp_path):
    fake = FakeStack()
    monkeypatch.setattr(re_mod, "semantic_search",
                        lambda v, hyde_passages=None: [dict(c, retriever="semantic") for c in CHUNKS])
    monkeypatch.setattr(re_mod, "keyword_search", lambda v: [])
    monkeypatch.setattr(re_mod, "rerank_with_retry", fake.rerank)
    monkeypatch.setattr(re_mod, "mmr_rerank", lambda q, results, top_k: results[:top_k])
    monkeypatch.setattr(re_mod, "load_parent_store", lambda: None)
    monkeypatch.setattr(re_mod.embedder, "enable_embedding_cache", lambda *a: None)

    def count_save():
        fake.cache_saves += 1
    monkeypatch.setattr(re_mod.embedder, "save_embedding_cache", count_save)
    fake.dataset = tmp_path / "labels.json"
    fake.dataset.write_text(json.dumps(DATASET), encoding="utf-8")
    fake.out = tmp_path / "out"
    return fake


def _run(stack, **kw):
    kw.setdefault("mode", "retrieval")
    kw.setdefault("pipeline", "rerank")
    return re_mod.run_eval(stack.dataset, stack.out, k=2, **kw)


def _crash_at(stack, question="question 3", **kw):
    """Run until the reranker hits an exhausted quota at ``question``; return the results path."""
    stack.fail[question] = CohereQuotaExhausted("Cohere rerank failed: monthly call quota is exhausted")
    with pytest.raises(CohereQuotaExhausted) as info:
        _run(stack, **kw)
    (path,) = stack.out.glob("*.json")
    return path, info.value


def _files(path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    meta, qtraces = read_trace(path.with_suffix(".jsonl"))
    return payload, meta, qtraces


# ── saved as it goes ──────────────────────────────────────────────────

def test_each_question_is_on_disk_as_soon_as_it_finishes(stack):
    seen = {}

    def peek(question):
        if question == "question 3":
            (path,) = stack.out.glob("*.json")
            seen["payload"], seen["meta"], seen["traces"] = _files(path)
    stack.on_rerank = peek
    _run(stack)
    assert seen["payload"]["status"] == "RUNNING" and seen["meta"]["status"] == "RUNNING"
    assert [r["id"] for r in seen["payload"]["results"]] == ["q1", "q2"]
    assert [t["id"] for t in seen["traces"]] == ["q1", "q2"]


def test_a_crash_keeps_what_finished_and_marks_the_run_incomplete(stack):
    path, error = _crash_at(stack)
    payload, meta, qtraces = _files(path)
    assert payload["status"] == meta["status"] == "INCOMPLETE"
    assert (payload["completed"], payload["dataset_size"]) == (2, 4)
    assert (meta["completed"], meta["n_questions"]) == (2, 4)
    assert payload["error"].startswith("CohereQuotaExhausted")
    assert payload["summary"]["n_questions"] == 2 and payload["summary"]["retrieval"]["hit_rate"] == 1.0
    assert [r["id"] for r in payload["results"]] == [t["id"] for t in qtraces] == ["q1", "q2"]
    assert stack.cache_saves == 1                          # embedding cache saved on the way out too
    assert any(f"--resume {path}" in note for note in error.__notes__)
    assert not list(stack.out.glob("*.tmp"))               # atomic writes leave nothing behind


def test_ctrl_c_is_saved_like_any_other_stop(stack):
    path, _ = _crash_at(stack)                             # warm-up crash, then interrupt the resume
    stack.fail["question 4"] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        _run(stack, resume=path)
    payload, _, qtraces = _files(path)
    assert payload["status"] == "INCOMPLETE" and [t["id"] for t in qtraces] == ["q1", "q2", "q3"]


# ── resume ────────────────────────────────────────────────────────────

def test_resume_runs_only_the_questions_that_did_not_finish(stack):
    path, _ = _crash_at(stack)
    before, before_meta, _ = _files(path)
    stack.reranked.clear()
    payload = _run(stack, resume=path)
    assert stack.reranked == ["question 3", "question 4"]          # q1, q2 not paid for again
    assert payload["status"] == "VALID" and payload["saved_to"] == str(path)
    saved, meta, qtraces = _files(path)
    assert [r["id"] for r in saved["results"]] == [t["id"] for t in qtraces] == ["q1", "q2", "q3", "q4"]
    assert meta["status"] == "VALID" and meta["completed"] == 4 and "error" not in saved
    assert meta["timestamp"] == before_meta["timestamp"] and len(meta["resumed_at"]) == 1
    assert saved["results"][:2] == before["results"]               # kept records untouched
    assert sorted(p.name for p in stack.out.iterdir()) == sorted(        # one run: results, trace, log
        [path.name, path.with_suffix(".jsonl").name, path.with_suffix(".log").name])


def test_resumed_run_scores_the_same_as_an_uninterrupted_one(stack, tmp_path):
    path, _ = _crash_at(stack)
    resumed = _run(stack, resume=path)
    clean = re_mod.run_eval(stack.dataset, tmp_path / "clean", mode="retrieval", pipeline="rerank", k=2)
    assert resumed["summary"] == clean["summary"]


def test_resume_accepts_the_trace_path_too(stack):
    path, _ = _crash_at(stack)
    assert _run(stack, resume=path.with_suffix(".jsonl"))["status"] == "VALID"


def test_resume_reruns_rerank_skipped_questions(stack):
    stack.skip = {"question 2"}
    payload = _run(stack)
    assert payload["status"] == "INVALID"
    stack.skip, stack.reranked = set(), []
    payload = _run(stack, resume=payload["saved_to"])
    assert stack.reranked == ["question 2"]
    assert payload["status"] == "VALID" and payload["summary"]["rerank_skips"] == 0


def test_resume_of_a_finished_run_makes_no_calls(stack):
    first = _run(stack)
    stack.reranked.clear()
    again = _run(stack, resume=first["saved_to"])
    assert stack.reranked == []
    assert again["summary"] == first["summary"] and again["status"] == "VALID"


def test_resume_after_a_kill_between_the_two_writes(stack):
    """Killed (no finally): the trace has a line the results JSON doesn't, plus a half-written line."""
    path, _ = _crash_at(stack)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["status"], payload["results"] = "RUNNING", payload["results"][:1]     # q2's results write lost
    path.write_text(json.dumps(payload), encoding="utf-8")
    with open(path.with_suffix(".jsonl"), "a", encoding="utf-8") as f:
        f.write('{"type": "question", "id": "q3", "sta')
    stack.reranked.clear()
    assert _run(stack, resume=path)["status"] == "VALID"
    assert stack.reranked == ["question 2", "question 3", "question 4"]
    _, meta, qtraces = _files(path)                                # strict read: file is clean again
    assert [t["id"] for t in qtraces] == ["q1", "q2", "q3", "q4"]


@pytest.mark.parametrize("change, expected", [
    ("pipeline", "pipeline is 'rerank' in the run but 'rrf' now"),
    ("labels", "changed since the run started"),
    ("flag", "bm25_fold_diacritics is"),
    ("index", "index is"),
])
def test_resume_refuses_a_different_setup(stack, monkeypatch, change, expected):
    path, _ = _crash_at(stack)
    kw = {"resume": path}
    if change == "pipeline":
        kw["pipeline"] = "rrf"
    elif change == "labels":
        stack.dataset.write_text(json.dumps([dict(q, gold_works=["afi"]) for q in DATASET]), encoding="utf-8")
    elif change == "flag":
        monkeypatch.setattr(settings, "bm25_fold_diacritics", not settings.bm25_fold_diacritics)
    else:
        monkeypatch.setattr(settings, "pinecone_index_name", "some-other-index")
    before = path.read_bytes(), path.with_suffix(".jsonl").read_bytes()
    stack.reranked.clear()
    with pytest.raises(ValueError, match=expected):
        _run(stack, **kw)
    assert stack.reranked == []                                     # refused before any call
    assert (path.read_bytes(), path.with_suffix(".jsonl").read_bytes()) == before


@pytest.fixture
def generation(monkeypatch):
    """Fake generation: ``fail`` maps a question to the error its next answer raises."""
    from src.generation import generator
    monkeypatch.setattr(re_mod, "expand_to_parents", lambda chunks, store: chunks)
    monkeypatch.setattr(re_mod, "reorder_chunks", lambda chunks: chunks)
    monkeypatch.setattr(re_mod, "build_context", lambda chunks: ("ctx", [{"citation_number": 1, "document": "d"}]))
    fake = {"fail": {}, "answered": []}

    def generate(question, context):
        if question in fake["fail"]:
            raise fake["fail"].pop(question)
        fake["answered"].append(question)
        return "Answer【1】. Consult a qualified practitioner (Vaidya)."
    monkeypatch.setattr(generator, "generate_answer", generate)
    return fake


def test_resume_reruns_questions_whose_generation_failed(stack, generation):
    generation["fail"]["question 2"] = RuntimeError("Error code: 400 - prompt is too long")   # one-question failure
    first = _run(stack, mode="both")
    assert first["status"] == "VALID" and first["summary"]["generation"]["answered"] == 3
    stack.reranked.clear()
    second = _run(stack, mode="both", resume=first["saved_to"])
    assert stack.reranked == ["question 2"]
    assert second["summary"]["generation"]["answered"] == 4


def test_generation_keeps_uncited_text_out_of_the_answer_body(stack, generation):
    # The fake answer ends in an uncited caution: it moves to the labeled section.
    payload, _, _ = _files(Path(_run(stack, mode="both")["saved_to"]))
    record = payload["results"][0]
    assert record["answer"] == ("Answer【1】.\n\nGeneral guidance (not from the cited sources):\n"
                                "- Consult a qualified practitioner (Vaidya).")
    assert (record["generation"]["uncited_moved"], record["generation"]["uncited_removed"]) == (1, 0)


# ── Anthropic account errors stop the run ─────────────────────────────

def _out_of_credits():
    return RuntimeError("Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', "
                        "'message': 'Your credit balance is too low to access the Anthropic API.'}}")


def test_out_of_credits_in_generation_stops_before_any_more_reranks(stack, generation):
    generation["fail"]["question 2"] = _out_of_credits()
    with pytest.raises(AnthropicAccountError, match="Claude generation failed: out of credits"):
        _run(stack, mode="both")
    assert stack.reranked == ["question 1", "question 2"]          # questions 3 and 4 never reranked
    (path,) = stack.out.glob("*.json")
    payload, meta, _ = _files(path)
    assert payload["status"] == meta["status"] == "INCOMPLETE"
    assert [r["id"] for r in payload["results"]] == ["q1"] and "AnthropicAccountError" in payload["error"]

    stack.reranked.clear()                                         # credits topped up: resume
    payload = _run(stack, mode="both", resume=path)
    assert stack.reranked == ["question 2", "question 3", "question 4"]
    assert payload["status"] == "VALID" and payload["summary"]["generation"]["answered"] == 4


@pytest.mark.parametrize("error", [
    RuntimeError("Error code: 401 - authentication_error: invalid x-api-key"),
    RuntimeError("You have reached your specified API usage limits. You will regain access on 2027-01-01."),
    RuntimeError("ANTHROPIC_API_KEY is not set."),
])
def test_other_account_errors_stop_the_run_too(stack, generation, error):
    generation["fail"]["question 1"] = error
    with pytest.raises(AnthropicAccountError):
        _run(stack, mode="both")
    assert stack.reranked == ["question 1"]


def test_sdk_status_codes_are_recognized():
    import anthropic
    import httpx
    from src.utils.anthropic_errors import account_error_reason

    def sdk_error(cls, status, message):
        response = httpx.Response(status, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
        return cls(message, response=response, body=None)
    assert "401" in account_error_reason(sdk_error(anthropic.AuthenticationError, 401, "invalid x-api-key"))
    assert "403" in account_error_reason(sdk_error(anthropic.PermissionDeniedError, 403, "not allowed"))
    assert account_error_reason(sdk_error(anthropic.BadRequestError, 400, "prompt is too long")) is None
    assert account_error_reason(sdk_error(anthropic.RateLimitError, 429, "rate limit exceeded")) is None
    assert account_error_reason(sdk_error(anthropic.InternalServerError, 529, "overloaded")) is None


def test_out_of_credits_in_the_judge_stops_the_run(stack, generation, monkeypatch):
    from src.evaluation import llm_judge

    class _Client:
        class messages:
            @staticmethod
            def create(**kw):
                raise _out_of_credits()
    monkeypatch.setattr(llm_judge, "_get_client", lambda: _Client())
    with pytest.raises(AnthropicAccountError, match="Claude judge failed"):
        _run(stack, mode="both", judge=True)
    assert stack.reranked == ["question 1"]


def test_out_of_credits_in_hyde_stops_before_that_questions_rerank(stack, monkeypatch):
    from src.query import hyde

    class _Client:
        class messages:
            @staticmethod
            def create(**kw):
                raise _out_of_credits()
    monkeypatch.setattr(re_mod, "generate_hypothetical_document", hyde.generate_hypothetical_document)
    monkeypatch.setattr(hyde, "_get_client", lambda: _Client())
    with pytest.raises(AnthropicAccountError, match="Claude HyDE failed"):
        _run(stack, use_hyde=True)
    assert stack.reranked == []                                    # HyDE runs before the rerank


# ── the header records what the stores contain ────────────────────────

def test_header_records_the_detected_stores_and_mismatches(stack, run_stores, monkeypatch):
    run_stores["text_flags"].update({flag: False for flag in BUILD_FLAGS})     # an old, unfolded build
    run_stores["sources"]["charaka_samhita_pv_sharma.pdf"] = 6168
    monkeypatch.setattr(settings, "bm25_fold_diacritics", True)                # queries fold
    monkeypatch.setattr(settings, "exclude_charaka", True)                     # settings claim an exclusion
    payload = _run(stack)
    _, meta, _ = _files(Path(payload["saved_to"]))
    assert meta["stores"]["text_flags"]["exclude_charaka"] is False            # from the stores, not settings
    assert "charaka_samhita_pv_sharma.pdf" in meta["stores"]["sources"]
    assert meta["query_settings"]["bm25_fold_diacritics"] is True
    assert len(meta["store_query_mismatches"]) == 1
    assert "built with False" in meta["store_query_mismatches"][0]


def test_resume_refuses_when_the_stores_changed(stack, run_stores):
    path, _ = _crash_at(stack)
    run_stores["bm25_chunks"], run_stores["pinecone"]["vectors"] = 22718, 22718   # re-ingest promoted meanwhile
    stack.reranked.clear()
    with pytest.raises(re_mod.ResumeMismatch, match=r"stores changed since the run started \(bm25_chunks"):
        _run(stack, resume=path)
    assert stack.reranked == []


def test_resume_tolerates_an_unknown_pinecone_count(stack, run_stores):
    path, _ = _crash_at(stack)
    run_stores["pinecone"]["vectors"] = None                       # Pinecone didn't answer this time
    assert _run(stack, resume=path)["status"] == "VALID"


def test_resume_settings_come_from_the_saved_run(stack):
    path, _ = _crash_at(stack, pipeline="rerank_mmr", config_name="my_mmr")
    kw = re_mod.resume_settings(path)
    assert kw == {"dataset_path": str(stack.dataset), "mode": "retrieval", "judge": False, "k": 2,
                  "use_hyde": False, "pipeline": "rerank_mmr", "config_name": "my_mmr", "resume": path,
                  "retrievers": ["semantic", "bm25"]}


# ── scripts/run_eval.py --resume ──────────────────────────────────────

def test_cli_resume_uses_the_saved_settings(stack, monkeypatch):
    path, _ = _crash_at(stack)
    cli = _load_script("run_eval")
    calls = []

    def fake_run_eval(**kw):
        calls.append(kw)
        return {"summary": {"rerank_skips": 0, "n_questions": 4}, "saved_to": str(path), "status": "VALID"}
    monkeypatch.setattr(cli, "run_eval", fake_run_eval)
    cli.main(["--resume", str(path)])
    (kw,) = calls
    assert kw["resume"] == str(path) and kw["pipeline"] == "rerank" and kw["mode"] == "retrieval"
    assert kw["dataset_path"] == str(stack.dataset) and kw["k"] == 2


def test_cli_resume_rejects_flags_that_would_change_the_run(stack, capsys):
    path, _ = _crash_at(stack)
    cli = _load_script("run_eval")
    with pytest.raises(SystemExit) as info:
        cli.main(["--resume", str(path), "--pipeline", "rrf", "--hyde"])
    assert info.value.code == 2
    assert "drop --hyde, --pipeline" in capsys.readouterr().err


# ── scripts/run_comparison.py --resume ────────────────────────────────

@pytest.fixture
def comparison(stack, monkeypatch, tmp_path):
    rc = _load_script("run_comparison")
    for flag in rc.NEW_TEXT_FLAGS:
        monkeypatch.setattr(settings, flag, True)          # restored at teardown ("before" turns them off)
    monkeypatch.setattr(rc, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(rc, "RUNS_DIR", tmp_path / "runs")
    old_build = {**copy.deepcopy(FAKE_STORES), "bm25_chunks": 100,
                 "text_flags": {flag: False for flag in BUILD_FLAGS}}      # what the before phase expects
    monkeypatch.setattr(rc, "_local_stores", lambda: copy.deepcopy(old_build))
    monkeypatch.setattr(rc, "_index_vector_count", lambda name: 100)
    monkeypatch.setattr(rc, "_count_cached_queries", lambda questions: len(questions))

    def main(*args):
        monkeypatch.setattr("sys.argv", ["run_comparison.py", "--phase", "before", "--dataset",
                                         str(stack.dataset), *args])
        rc.main()
    rc.run = main
    return rc


def test_comparison_phase_resumes_where_it_stopped(stack, comparison, capsys):
    rc = comparison
    stack.fail["question 3"] = CohereQuotaExhausted("monthly quota")
    with pytest.raises(SystemExit) as info:
        rc.run("--run")
    assert "--run --resume" in str(info.value.code)
    (phase_dir,) = rc.RUNS_DIR.iterdir()
    status = {p.name.split("_")[-1]: json.loads(p.read_text())["status"] for p in phase_dir.glob("*.json")}
    assert status == {"rrf.json": "VALID", "rerank.json": "INCOMPLETE"}
    capsys.readouterr()

    rc.run("--resume")                                     # dry run: what's left and what it costs
    out = capsys.readouterr().out
    assert "rrf          all runs finished (0 of 4 questions left)" in out
    assert "(2 of 4 questions left)" in out and "'rerank': 2" in out and "DRY RUN" in out
    assert stack.reranked == ["question 1", "question 2"]

    rc.run("--run", "--resume")
    assert stack.reranked == ["question 1", "question 2", "question 3", "question 4"]
    assert len(list(phase_dir.glob("*.jsonl"))) == 2       # rrf not re-run, rerank continued in place
    report = json.loads((phase_dir / "comparison.json").read_text())
    assert {name: len(files) for name, files in report["trace_files"].items()} == {"rrf": 1, "rerank": 1}
    assert report["summaries"]["rerank"][0]["n_questions"] == 4


def test_comparison_resume_refuses_changed_labels_without_suggesting_a_retry(stack, comparison):
    rc = comparison
    stack.fail["question 3"] = CohereQuotaExhausted("monthly quota")
    with pytest.raises(SystemExit):
        rc.run("--run")
    stack.dataset.write_text(json.dumps([dict(q, gold_works=["afi"]) for q in DATASET]), encoding="utf-8")
    stack.reranked.clear()
    with pytest.raises(SystemExit) as info:
        rc.run("--run", "--resume")
    message = str(info.value.code)
    assert message.startswith("Aborting: Can't resume") and "changed since the run started" in message
    assert "Continue with" not in message and stack.reranked == []


def test_unfinished_runs_never_reach_a_report(stack, comparison):
    rc = comparison
    path, _ = _crash_at(stack)                             # an INCOMPLETE run beside a VALID one
    _run(stack)
    assert [m["status"] for m, _ in rc.load_phase_runs(path.parent)["rerank"]] == ["VALID"]


def test_after_phase_compares_against_the_newest_finished_before_phase(comparison):
    rc = comparison
    finished, stopped = rc.RUNS_DIR / "before_20261201_000000", rc.RUNS_DIR / "before_20261202_000000"
    for d in (finished, stopped):
        d.mkdir(parents=True)
    (finished / "comparison.json").write_text("{}")
    assert rc.latest_phase_dir("before") == stopped
    assert rc.latest_phase_dir("before", complete=True) == finished
