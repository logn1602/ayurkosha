"""
AyurKosha — Cohere Cross-Encoder Reranking
Second-stage reranking of the fused candidate set. Unlike the bi-encoder
retrieval (which embeds query and passage separately), the cross-encoder reads
the query and each passage *together*, giving a much sharper relevance signal.

Model: rerank-multilingual-v3.0 (handles Sanskrit/Hindi/English passages).

Fails safe: if the Cohere call errors (network / rate limit / no key), the
original top_n candidates are returned unchanged so the pipeline degrades
gracefully instead of breaking.

The eval uses ``rerank_with_retry`` instead: it paces calls under
settings.cohere_rerank_calls_per_min, retries 429s and transient network
errors (dropped connections, timeouts, 5xx; src/utils/retry.py) with
exponential backoff, and reports whether reranking was ultimately skipped,
since an unranked fallback silently contaminates retrieval metrics. A
monthly-quota 429 raises CohereQuotaExhausted immediately (no retries) so the
eval aborts clearly; any other error (e.g. a bad request) skips without retry.
A skip comes back as a RerankSkip saying why (cap hit, timeout, rate limited
or API error), and ``set_call_cap`` limits how many requests the eval may send.

Build this in: Phase 3, Step 4
"""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from typing import Any

from config.settings import settings
from src.ingestion.context_headers import contextual_text
from src.ingestion.embedder import _is_rate_limit, raise_if_quota_exhausted
from src.utils.redact import redact
from src.utils.retry import is_timeout_error, is_transient_error

logger = logging.getLogger(__name__)

RERANK_MODEL = "rerank-multilingual-v3.0"

_client = None
# Monotonic time of the last paced rerank call (rerank_with_retry only).
_last_call_at: float | None = None
# Requests rerank_with_retry may still send (None: no cap), and how many it has sent.
_call_cap: int | None = None
_calls_sent = 0

SKIP_REASONS = ("cap hit", "timeout", "rate limited", "API error")


@dataclass(frozen=True)
class RerankSkip:
    """Why rerank_with_retry fell back to the unranked list.

    Truthy, so a caller that only asks ``if skipped`` keeps working.
    ``attempts`` counts the requests sent for this query (0 when the cap
    stopped it before the first).
    """

    reason: str
    attempts: int
    error: str = ""

    def __bool__(self) -> bool:
        return True

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def set_call_cap(cap: int | None) -> None:
    """Let rerank_with_retry send at most ``cap`` more requests (None: no cap).

    Retries count. Once the cap is reached, rerank_with_retry returns the
    unranked list with reason "cap hit" without calling Cohere.
    """
    global _call_cap, _calls_sent
    _call_cap, _calls_sent = cap, 0


def calls_sent() -> int:
    """Requests rerank_with_retry has sent since the last set_call_cap."""
    return _calls_sent


def _get_client():
    global _client
    if _client is not None:
        return _client
    import cohere

    if not settings.cohere_api_key:
        raise RuntimeError("COHERE_API_KEY is not set.")
    _client = cohere.Client(api_key=settings.cohere_api_key)
    return _client


def rerank(
    query: str,
    results: list[dict[str, Any]],
    top_n: int | None = None,
    model: str = RERANK_MODEL,
    query_id: str | None = None,
) -> list[dict[str, Any]]:
    """Rerank candidate results against the query with a Cohere cross-encoder.

    Args:
        query: The (original) user query.
        results: Candidate result dicts, each with a ``text`` field.
        top_n: Keep this many after reranking (default settings.rerank_first_pass_n).
        model: Cohere rerank model id.
        query_id: Request id included in the skip warning, so a degraded
            answer can be traced back to its request.

    Returns:
        Reranked result dicts (<= top_n), each with an added ``rerank_score``
        and recomputed ``rank``. On any error, returns the input's first top_n
        unchanged.
    """
    top_n = top_n or settings.rerank_first_pass_n
    if not results:
        return []

    keep = min(top_n, len(results))
    try:
        return _call_rerank(query, results, keep, model)
    except Exception as exc:  # noqa: BLE001 — degrade gracefully on any failure
        logger.warning("Rerank SKIPPED for query_id=%s: Cohere rerank failed (%s); "
                       "returning unranked top %d.", query_id or "-", exc, keep)
        return results[:keep]


def rerank_with_retry(
    query: str,
    results: list[dict[str, Any]],
    top_n: int | None = None,
    model: str = RERANK_MODEL,
) -> tuple[list[dict[str, Any]], bool | RerankSkip]:
    """Rerank with client-side pacing and retry/backoff (eval path).

    429s and transient network errors are retried up to
    settings.rerank_max_retries times, waiting rerank_backoff_base seconds,
    doubled each retry.

    Returns:
        ``(results, skipped)``. ``skipped`` is False when reranking worked. When
        it failed after all retries, hit an error a retry can't fix, or the call
        cap (set_call_cap) was reached, the unranked top_n fallback is returned
        and ``skipped`` is a RerankSkip with the reason.

    Raises:
        CohereQuotaExhausted: the key's monthly quota is used up.
    """
    top_n = top_n or settings.rerank_first_pass_n
    if not results:
        return [], False

    global _calls_sent
    keep = min(top_n, len(results))
    retries = settings.rerank_max_retries
    for attempt in range(retries + 1):
        if _call_cap is not None and _calls_sent >= _call_cap:
            logger.warning("Rerank SKIPPED: the cap of %d rerank call(s) is reached; not calling Cohere, "
                           "returning unranked top %d.", _call_cap, keep)
            return results[:keep], RerankSkip("cap hit", attempt, f"cap of {_call_cap} rerank call(s) reached")
        _pace()
        _calls_sent += 1
        try:
            ranked = _call_rerank(query, results, keep, model)
        except Exception as exc:  # noqa: BLE001: Cohere raises varied error types
            raise_if_quota_exhausted(exc, "rerank")
            rate_limited = _is_rate_limit(exc)
            if not (rate_limited or is_transient_error(exc)) or attempt == retries:
                reason = "rate limited" if rate_limited else "timeout" if is_timeout_error(exc) else "API error"
                logger.warning("Rerank SKIPPED: Cohere rerank failed after %d attempt(s) (%s: %s); "
                               "returning unranked top %d.", attempt + 1, reason, exc, keep)
                return results[:keep], RerankSkip(reason, attempt + 1, redact(f"{type(exc).__name__}: {exc}"))
            wait = settings.rerank_backoff_base * (2 ** attempt)
            logger.warning("Cohere rerank %s (attempt %d/%d); retrying in %.1fs.",
                           "rate-limited" if rate_limited else f"network error ({exc})",
                           attempt + 1, retries + 1, wait)
            time.sleep(wait)
            continue
        if attempt:
            logger.info("Cohere rerank succeeded on attempt %d/%d.", attempt + 1, retries + 1)
        return ranked, False
    raise AssertionError("unreachable: the last attempt returns")  # pragma: no cover


def _pace() -> None:
    """Sleep so paced calls stay under settings.cohere_rerank_calls_per_min."""
    global _last_call_at
    rate = settings.cohere_rerank_calls_per_min
    if rate > 0 and _last_call_at is not None:
        wait = 60.0 / rate - (time.monotonic() - _last_call_at)
        if wait > 0:
            time.sleep(wait)
    _last_call_at = time.monotonic()


def _call_rerank(
    query: str,
    results: list[dict[str, Any]],
    keep: int,
    model: str,
) -> list[dict[str, Any]]:
    """One Cohere rerank call; returns the top `keep` results with scores."""
    client = _get_client()
    resp = client.rerank(
        query=query,
        documents=[contextual_text(r) for r in results],   # header + text when present
        top_n=keep,
        model=model,
    )
    reranked: list[dict[str, Any]] = []
    for rank, item in enumerate(resp.results):
        r = dict(results[item.index])
        r["rerank_score"] = float(item.relevance_score)
        r["rank"] = rank
        reranked.append(r)
    logger.info("Cohere rerank: %d candidates -> top %d.",
                len(results), len(reranked))
    return reranked
