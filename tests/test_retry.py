"""Tests for src/utils/retry.py and the Pinecone retry wrapper (offline, faked index, no waiting).

Run: python -m pytest tests/test_retry.py
"""

import httpx
import pytest
from cohere.errors import BadRequestError, ServiceUnavailableError, TooManyRequestsError, UnauthorizedError
from pinecone.openapi_support.exceptions import PineconeApiException, ServiceException, UnauthorizedException
from urllib3 import exceptions as u3

from src.ingestion import pinecone_store as ps
from src.utils.retry import is_transient_error


def _caused_by(cause):
    try:
        raise cause
    except Exception as exc:  # noqa: BLE001
        try:
            raise RuntimeError("pinecone call failed") from exc
        except RuntimeError as wrapped:
            return wrapped


@pytest.mark.parametrize("exc", [
    ConnectionResetError("Connection reset by peer"),
    TimeoutError(),
    httpx.ConnectError("connect failed"),
    httpx.ReadTimeout("read"),
    httpx.RemoteProtocolError("peer closed connection"),
    u3.ProtocolError("Connection aborted."),
    u3.MaxRetryError(pool=None, url="/query", reason=None),
    ServiceException(status=503, reason="Service Unavailable"),
    PineconeApiException(status=429, reason="Too Many Requests"),
    ServiceUnavailableError(body={"message": "down"}),
    TooManyRequestsError(body={"message": "slow down"}),
    RuntimeError("HTTPSConnectionPool: Read timed out."),
    _caused_by(ConnectionResetError()),
])
def test_transient_errors(exc):
    assert is_transient_error(exc)


@pytest.mark.parametrize("exc", [
    ValueError("bad request"),
    RuntimeError("invalid api key"),
    PineconeApiException(status=400, reason="Bad Request"),
    UnauthorizedException(status=401, reason="Unauthorized"),
    BadRequestError(body={"message": "too many documents"}),
    UnauthorizedError(body={"message": "invalid api token"}),
    _caused_by(ValueError("vector dimension 512 does not match 1024")),
])
def test_permanent_errors(exc):
    assert not is_transient_error(exc)


# ── Pinecone query / fetch retries ────────────────────────────────────

class _FakeIndex:
    """Raises the queued errors in order, then answers."""

    def __init__(self, errors=()):
        self.errors = list(errors)
        self.calls = 0

    def _next(self):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)

    def query(self, **kwargs):
        self._next()
        return {"matches": [{"id": "c1", "score": 0.9, "metadata": {"text": "t", "parent_id": "p1"}}]}

    def fetch(self, ids):
        self._next()
        return {"vectors": {i: {} for i in ids}}


@pytest.fixture
def sleeps(monkeypatch):
    out: list[float] = []
    monkeypatch.setattr(ps.time, "sleep", out.append)
    return out


def test_query_retries_transient_errors_with_backoff(sleeps):
    index = _FakeIndex([ServiceException(status=503), ConnectionResetError()])
    results = ps.query([0.1], top_k=1, index=index)
    assert index.calls == 3
    assert sleeps == [ps.NET_BACKOFF, ps.NET_BACKOFF * 2]
    assert results[0]["chunk_id"] == "c1" and results[0]["parent_id"] == "p1"


def test_query_raises_a_permanent_error_at_once(sleeps):
    index = _FakeIndex([PineconeApiException(status=400, reason="Bad Request")])
    with pytest.raises(PineconeApiException):
        ps.query([0.1], top_k=1, index=index)
    assert index.calls == 1 and sleeps == []


def test_query_gives_up_after_the_last_attempt_without_a_final_sleep(sleeps):
    index = _FakeIndex([ConnectionResetError()] * 10)
    with pytest.raises(RuntimeError, match="query failed after"):
        ps.query([0.1], top_k=1, index=index)
    assert index.calls == ps.NET_RETRIES
    assert len(sleeps) == ps.NET_RETRIES - 1


def test_fetch_still_retries_every_error(sleeps):
    index = _FakeIndex([ValueError("odd"), ValueError("odd")])      # not transient, retried anyway
    assert ps.fetch_existing_ids(["a"], index=index) == {"a"}
    assert index.calls == 3 and sleeps == [ps.NET_BACKOFF, ps.NET_BACKOFF * 2]
