"""Tests for src/reranking/cohere_rerank.py retry / pacing / fallback logic.

The Cohere client and time.sleep are faked — no live API calls, no waiting.

Run: python -m pytest tests/test_cohere_rerank.py
"""

from types import SimpleNamespace

import pytest

from config.settings import settings
from src.reranking import cohere_rerank as cr

CANDIDATES = [{"chunk_id": f"c{i}", "text": f"passage {i}"} for i in range(4)]


class _FakeClient:
    """Raises the queued errors in order, then returns a reversed ranking."""

    def __init__(self, errors=()):
        self.errors = list(errors)
        self.calls = 0

    def rerank(self, query, documents, top_n, model):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        order = list(range(len(documents)))[::-1][:top_n]
        return SimpleNamespace(results=[
            SimpleNamespace(index=i, relevance_score=1.0 - n / 10) for n, i in enumerate(order)
        ])


@pytest.fixture
def fake(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(cr.time, "sleep", sleeps.append)
    monkeypatch.setattr(cr, "_last_call_at", None)
    monkeypatch.setattr(settings, "rerank_max_retries", 3)
    monkeypatch.setattr(settings, "rerank_backoff_base", 6.0)
    monkeypatch.setattr(settings, "cohere_rerank_calls_per_min", 0)
    monkeypatch.setattr(cr, "_call_cap", None)
    monkeypatch.setattr(cr, "_calls_sent", 0)

    def install(errors=()):
        client = _FakeClient(errors)
        monkeypatch.setattr(cr, "_get_client", lambda: client)
        return client

    install.sleeps = sleeps
    return install


def _rate_limit():
    return RuntimeError("status_code: 429, Trial key limited to 10 API calls / minute")


def test_retry_succeeds_after_rate_limits_with_exponential_backoff(fake):
    client = fake([_rate_limit(), _rate_limit()])
    out, skipped = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert not skipped
    assert client.calls == 3
    assert fake.sleeps == [6.0, 12.0]
    assert [r["chunk_id"] for r in out] == ["c3", "c2"]
    assert out[0]["rerank_score"] == 1.0


def test_retry_exhausted_marks_skipped(fake):
    client = fake([_rate_limit()] * 10)
    out, skipped = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert skipped
    assert client.calls == 4                    # 1 try + 3 retries
    assert [r["chunk_id"] for r in out] == ["c0", "c1"]   # unranked fallback


def test_non_rate_limit_error_skips_without_retry(fake):
    client = fake([ValueError("bad request")])
    out, skipped = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert skipped
    assert client.calls == 1
    assert fake.sleeps == []


def test_network_errors_are_retried_with_backoff(fake):
    import httpx
    from cohere.errors import ServiceUnavailableError
    client = fake([httpx.ConnectError("Connection reset by peer"), ServiceUnavailableError(body={})])
    out, skipped = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert not skipped
    assert client.calls == 3
    assert fake.sleeps == [6.0, 12.0]
    assert [r["chunk_id"] for r in out] == ["c3", "c2"]


def test_persistent_network_error_marks_skipped_after_all_retries(fake):
    client = fake([ConnectionResetError("Connection reset by peer")] * 10)
    out, skipped = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert skipped
    assert client.calls == 4                    # 1 try + 3 retries
    assert fake.sleeps == [6.0, 12.0, 24.0]


def test_bad_request_status_is_not_retried(fake):
    from cohere.errors import BadRequestError
    client = fake([BadRequestError(body={"message": "invalid model"})])
    _, skipped = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert skipped
    assert client.calls == 1 and fake.sleeps == []


def test_pacing_spaces_calls_by_configured_rate(fake, monkeypatch):
    fake()
    monkeypatch.setattr(settings, "cohere_rerank_calls_per_min", 10)
    clock = iter([100.0, 101.0, 101.0])
    monkeypatch.setattr(cr.time, "monotonic", lambda: next(clock))
    cr.rerank_with_retry("q", CANDIDATES)       # first call: no wait
    cr.rerank_with_retry("q", CANDIDATES)       # 1s later: wait the other 5s
    assert fake.sleeps == [pytest.approx(5.0)]


def test_production_rerank_still_falls_back_without_retry(fake):
    client = fake([_rate_limit()])
    out = cr.rerank("q", CANDIDATES, top_n=2)
    assert client.calls == 1
    assert [r["chunk_id"] for r in out] == ["c0", "c1"]


def test_empty_results(fake):
    assert cr.rerank_with_retry("q", []) == ([], False)


def test_production_skip_warning_includes_query_id(fake, caplog):
    fake([_rate_limit()])
    with caplog.at_level("WARNING", logger=cr.logger.name):
        cr.rerank("q", CANDIDATES, top_n=2, query_id="abc123")
    assert "query_id=abc123" in caplog.text
    assert "SKIPPED" in caplog.text


# ── monthly-quota 429s fail fast ──────────────────────────────────────

def _monthly_quota():
    return RuntimeError("status_code: 429, You are using a Trial key, which is limited "
                        "to 1000 API calls / month.")


def test_rerank_with_retry_raises_immediately_on_monthly_quota(fake):
    from src.ingestion.embedder import CohereQuotaExhausted
    client = fake([_monthly_quota()])
    with pytest.raises(CohereQuotaExhausted, match="monthly call quota"):
        cr.rerank_with_retry("q", CANDIDATES)
    assert client.calls == 1
    assert fake.sleeps == []


def test_monthly_quota_after_a_network_error_still_raises_at_once(fake):
    from src.ingestion.embedder import CohereQuotaExhausted
    client = fake([ConnectionResetError(), _monthly_quota()])
    with pytest.raises(CohereQuotaExhausted):
        cr.rerank_with_retry("q", CANDIDATES)
    assert client.calls == 2
    assert fake.sleeps == [6.0]                 # only the network retry waited


def test_embed_raises_immediately_on_monthly_quota(monkeypatch):
    from src.ingestion import embedder
    calls = []

    class _Client:
        def embed(self, **kwargs):
            calls.append(kwargs)
            raise _monthly_quota()

    monkeypatch.setattr(embedder, "_get_client", lambda: _Client())
    monkeypatch.setattr(embedder.time, "sleep", lambda s: pytest.fail("should not sleep"))
    with pytest.raises(embedder.CohereQuotaExhausted):
        embedder.embed_query("joint pain")
    assert len(calls) == 1


def test_per_minute_limit_is_not_treated_as_quota():
    from src.ingestion.embedder import _is_quota_exhausted
    assert not _is_quota_exhausted(_rate_limit())
    assert _is_quota_exhausted(_monthly_quota())


# ── skip reasons and the call cap ─────────────────────────────────────

def test_skip_says_rate_limited_after_retries(fake):
    fake([_rate_limit()] * 10)
    _, skip = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert isinstance(skip, cr.RerankSkip) and skip
    assert (skip.reason, skip.attempts) == ("rate limited", 4)
    assert "429" in skip.error


def test_skip_says_api_error_for_a_bad_request(fake):
    fake([ValueError("bad request")])
    _, skip = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert skip.as_dict() == {"reason": "API error", "attempts": 1, "error": "ValueError: bad request"}


def test_skip_says_timeout_when_every_attempt_timed_out(fake):
    import httpx
    fake([httpx.ReadTimeout("The read operation timed out")] * 10)
    _, skip = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert (skip.reason, skip.attempts) == ("timeout", 4)


def test_cap_stops_before_calling_cohere(fake):
    client = fake()
    cr.set_call_cap(1)
    _, first = cr.rerank_with_retry("q1", CANDIDATES, top_n=2)
    out, second = cr.rerank_with_retry("q2", CANDIDATES, top_n=2)
    assert first is False and client.calls == 1 == cr.calls_sent()
    assert (second.reason, second.attempts) == ("cap hit", 0)
    assert [r["chunk_id"] for r in out] == ["c0", "c1"]          # unranked fallback


def test_cap_counts_retries(fake):
    client = fake([_rate_limit()] * 5)
    cr.set_call_cap(2)
    _, skip = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert client.calls == 2
    assert (skip.reason, skip.attempts) == ("cap hit", 2)


def test_success_after_a_retry_is_logged(fake, caplog):
    fake([_rate_limit()])
    with caplog.at_level("INFO", logger=cr.logger.name):
        _, skip = cr.rerank_with_retry("q", CANDIDATES, top_n=2)
    assert skip is False
    assert "rate-limited (attempt 1/4)" in caplog.text
    assert "succeeded on attempt 2/4" in caplog.text
