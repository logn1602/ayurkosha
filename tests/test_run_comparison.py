"""Tests for scripts/run_comparison.py: budget, run counts, phase checks (offline).

Run: python -m pytest tests/test_run_comparison.py
"""

import importlib.util
import sys
from pathlib import Path

import pytest

from config.settings import settings

_SPEC = importlib.util.spec_from_file_location(
    "run_comparison", Path(__file__).resolve().parents[1] / "scripts" / "run_comparison.py")
rc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rc)


def test_only_hyde_configs_repeat():
    assert [rc.runs_for(c, 3) for c in rc.PHASES["after"]] == [1, 1, 1, 3]
    assert [rc.runs_for(c, 3) for c in rc.PHASES["before"]] == [1, 1]


def test_phase_estimates():
    before = rc.estimate_calls(rc.PHASES["before"], 30, cached_queries=0)
    assert before["cohere"] == {"query_embed": 30, "rerank": 30, "mmr_embed": 0, "hyde_embed": 0, "total": 60}
    after = rc.estimate_calls(rc.PHASES["after"], 30, cached_queries=30)
    # rerank: rerank + rerank_mmr + 3 HyDE runs = 5 x 30
    assert after["cohere"] == {"query_embed": 0, "rerank": 150, "mmr_embed": 30, "hyde_embed": 90, "total": 270}
    assert after["claude_haiku"] == 90


def test_resume_estimate_counts_only_what_is_left():
    before = rc.estimate_calls(rc.PHASES["before"], 30, cached_queries=30, remaining={"rrf": 0, "rerank": 12})
    assert before["cohere"] == {"query_embed": 0, "rerank": 12, "mmr_embed": 0, "hyde_embed": 0, "total": 12}
    after = rc.estimate_calls(rc.PHASES["after"], 30, cached_queries=30,
                              remaining={"rrf": 0, "rerank": 0, "rerank_mmr": 5, "rerank_hyde": 40})
    assert after["cohere"] == {"query_embed": 0, "rerank": 45, "mmr_embed": 5, "hyde_embed": 40, "total": 90}
    assert after["claude_haiku"] == 40


def test_fresh_phase_plans_new_runs_only():
    dataset = [{"id": f"q{i}"} for i in range(30)]
    tasks = rc.plan_tasks(rc.PHASES["after"], 3, dataset)
    assert {name: [left for _, left in todo] for name, todo in tasks.items()} == {
        "rrf": [30], "rerank": [30], "rerank_mmr": [30], "rerank_hyde": [30, 30, 30]}
    assert all(path is None for todo in tasks.values() for path, _ in todo)


def test_full_budget_fits_with_margin():
    b = rc.full_budget(30, cached_queries=0)
    assert (b["before"], b["reingest"], b["after"]) == (60, 237, 270)
    assert b["total"] == 567 and b["margin"] == 433
    assert b["total"] <= 0.6 * rc.TRIAL_CALLS_PER_MONTH


def test_reingest_plan_quotes_the_same_comparison_budget():
    spec = importlib.util.spec_from_file_location(
        "reingest", Path(__file__).resolve().parents[1] / "scripts" / "reingest.py")
    reingest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reingest)
    b = rc.full_budget(30, cached_queries=30)        # the 30 query embeddings are cached
    assert reingest.COMPARISON_CALLS == b["before"] + b["after"] == 300
    assert b["reingest"] + reingest.COMPARISON_CALLS == b["total"] == 537


@pytest.mark.parametrize("phase, vectors, chunks, headers, ok", [
    ("before", 46827, 46826, False, True),    # old index + old stores (1 stray vector)
    ("before", 46827, 22718, True, False),    # new stores promoted already
    ("before", 46827, 46826, True, False),    # headers mean the new build
    ("after", 22718, 22718, True, True),      # new index + new stores
    ("after", 46827, 22718, True, False),     # .env still points at the old index
    ("after", 22718, 22718, False, False),    # stores not promoted
    ("recheck", 22718, 22718, True, True),    # re-embedded in place: same counts, headers
    ("recheck", 22718, 22718, False, False),
])
def test_consistency_checks(phase, vectors, chunks, headers, ok):
    assert (rc.consistency_error(phase, vectors, chunks, headers) is None) == ok


def test_before_phase_turns_every_new_text_flag_off(monkeypatch, capsys):
    for flag in rc.NEW_TEXT_FLAGS:
        monkeypatch.setattr(settings, flag, True)          # restored at teardown
    monkeypatch.setattr(sys, "argv", ["run_comparison.py", "--phase", "before"])
    rc.main()                                              # dry run: no API calls
    assert all(getattr(settings, f) is False for f in rc.NEW_TEXT_FLAGS)
    out = capsys.readouterr().out
    # The exact total depends on how many query embeddings are cached already.
    assert "DRY RUN" in out and "of 1000/month" in out and "bm25_fold_diacritics=False" in out


def test_after_phase_keeps_flags(monkeypatch):
    for flag in rc.NEW_TEXT_FLAGS:
        monkeypatch.setattr(settings, flag, True)
    monkeypatch.setattr(sys, "argv", ["run_comparison.py", "--phase", "after"])
    rc.main()
    assert all(getattr(settings, f) is True for f in rc.NEW_TEXT_FLAGS)


def test_recheck_phase_runs_rrf_and_rerank_against_the_last_recheck_or_after(monkeypatch, capsys):
    assert rc.PHASES["recheck"] == ["rrf", "rerank"] and rc.BASELINE["recheck"] == ("recheck", "after")
    assert rc.estimate_calls(rc.PHASES["recheck"], 30, cached_queries=30)["cohere"]["total"] == 30
    monkeypatch.setattr(sys, "argv", ["run_comparison.py", "--phase", "recheck"])
    rc.main()                                              # dry run: no API calls
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "Full budget" not in out


def _phase_dirs(root, *names, complete=()):
    for name in names:
        (root / name).mkdir()
        if name in complete:
            (root / name / "comparison.json").write_text("{}")


def test_recheck_baseline_is_the_last_complete_recheck_before_it(monkeypatch, tmp_path):
    monkeypatch.setattr(rc, "RUNS_DIR", tmp_path)
    _phase_dirs(tmp_path, "after_20261210_022928", "recheck_20261210_153458", "recheck_20261211_090000",
                "recheck_20261211_100000", complete=("after_20261210_022928", "recheck_20261210_153458",
                                                     "recheck_20261211_100000"))
    new = tmp_path / "recheck_20261212_080000"                 # about to start
    assert rc.baseline_dir("recheck", new) == ("recheck", tmp_path / "recheck_20261211_100000")
    # resuming an older recheck: never itself or a later folder; incomplete folders are skipped
    resumed = tmp_path / "recheck_20261211_100000"
    assert rc.baseline_dir("recheck", resumed) == ("recheck", tmp_path / "recheck_20261210_153458")


def test_first_recheck_is_compared_with_after(monkeypatch, tmp_path):
    monkeypatch.setattr(rc, "RUNS_DIR", tmp_path)
    _phase_dirs(tmp_path, "before_1", "after_1", "recheck_1", complete=("before_1", "after_1"))
    assert rc.baseline_dir("recheck", tmp_path / "recheck_1") == ("after", tmp_path / "after_1")
    assert rc.baseline_dir("after", tmp_path / "after_2") == ("before", tmp_path / "before_1")
    assert rc.baseline_dir("before", tmp_path / "before_2") == (None, None)
