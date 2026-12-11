"""
AyurKosha: transient error detection
Tells a passing network failure (dropped connection, timeout, 5xx, 429) apart
from a real error (bad request, bad key), so API callers retry only what a
retry can fix. Used by the Pinecone query and the eval's Cohere rerank.

An exhausted monthly quota is not this module's business: callers check for it
first and stop (embedder.raise_if_quota_exhausted).
"""

from __future__ import annotations

TRANSIENT_STATUS = frozenset({408, 429, 500, 502, 503, 504})

# Fallback for SDKs that flatten the cause into a message.
_TRANSIENT_PHRASES = (
    "connection reset", "connection aborted", "connection refused", "connection error",
    "timed out", "timeout", "temporarily unavailable", "temporary failure in name resolution",
    "name or service not known", "nodename nor servname", "remote end closed",
    "server disconnected", "bad gateway", "service unavailable", "gateway timeout",
)


def _transient_types() -> tuple[type[BaseException], ...]:
    """Network error classes of the HTTP stacks the SDKs use (httpx: Cohere, urllib3: Pinecone)."""
    types: list[type[BaseException]] = [ConnectionError, TimeoutError]
    try:
        import httpx
        types += [httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError]
    except ImportError:  # pragma: no cover
        pass
    try:
        from urllib3 import exceptions as u3
        types += [u3.ProtocolError, u3.TimeoutError, u3.NewConnectionError, u3.MaxRetryError]
    except ImportError:  # pragma: no cover
        pass
    return tuple(types)


def _http_status(exc: BaseException) -> int | None:
    """HTTP status carried by an SDK error (Cohere: status_code, Pinecone: status), if any."""
    for attr in ("status_code", "status", "http_status"):
        value = getattr(exc, attr, None)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    value = getattr(getattr(exc, "response", None), "status_code", None)
    return value if isinstance(value, int) else None


def is_transient_error(exc: BaseException) -> bool:
    """True if the same request could succeed when retried later.

    Checks the error and its causes: a network error class, then an HTTP
    status (408, 429 or 5xx are transient; any other status is not), then the
    message.
    """
    types = _transient_types()
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, types):
            return True
        status = _http_status(current)
        if status is not None:
            return status in TRANSIENT_STATUS
        text = str(current).lower()
        if any(phrase in text for phrase in _TRANSIENT_PHRASES):
            return True
        current = current.__cause__ or current.__context__
    return False


TIMEOUT_STATUS = frozenset({408, 504})
_TIMEOUT_PHRASES = ("timed out", "timeout")


def _timeout_types() -> tuple[type[BaseException], ...]:
    types: list[type[BaseException]] = [TimeoutError]
    try:
        import httpx
        types.append(httpx.TimeoutException)
    except ImportError:  # pragma: no cover
        pass
    try:
        from urllib3 import exceptions as u3
        types.append(u3.TimeoutError)
    except ImportError:  # pragma: no cover
        pass
    return tuple(types)


def is_timeout_error(exc: BaseException) -> bool:
    """True if the error, or one of its causes, is a timeout.

    A timeout class (built-in, httpx, urllib3), an HTTP 408 or 504, or a
    message that says the request timed out. Used to label why a call was
    given up on; is_transient_error decides whether to retry it.
    """
    types = _timeout_types()
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, types):
            return True
        status = _http_status(current)
        if status is not None:
            return status in TIMEOUT_STATUS
        text = str(current).lower()
        if any(phrase in text for phrase in _TIMEOUT_PHRASES):
            return True
        current = current.__cause__ or current.__context__
    return False
