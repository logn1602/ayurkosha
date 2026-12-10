"""
AyurKosha: Anthropic account errors
Errors after which no Claude call can succeed: the credit balance is used up,
a billing or usage limit blocks the account, or the API key is missing,
rejected (401) or not allowed (403). The eval stops on these at once, like the
Cohere monthly quota (embedder.CohereQuotaExhausted), instead of treating
them as per-question failures and spending a Cohere rerank on every
remaining question before its Claude call fails too.
"""

from __future__ import annotations

_BILLING_PHRASES = (
    "credit balance", "purchase credits", "plans & billing", "billing",
    "usage limit", "spend limit", "payment required",
)


class AnthropicAccountError(RuntimeError):
    """The Anthropic account can't make calls (credits, billing, or key); retrying won't help."""


def account_error_reason(exc: BaseException) -> str | None:
    """Why ``exc`` (from a Claude call) means no later call can succeed, or None."""
    text = str(exc).lower()
    status = getattr(exc, "status_code", None)
    if "anthropic_api_key is not set" in text:
        return "ANTHROPIC_API_KEY is not set"
    if status == 402 or any(phrase in text for phrase in _BILLING_PHRASES):
        return "out of credits, or blocked by a billing or usage limit"
    # The API's error types also appear in the message, e.g. when an SDK error is wrapped.
    if status == 401 or "authentication_error" in text:
        return "the API key was rejected (401)"
    if status == 403 or "permission_error" in text:
        return "the API key is not allowed to make this call (403)"
    return None


def raise_if_account_error(exc: BaseException, operation: str) -> None:
    """Re-raise an account error from a Claude ``operation`` as AnthropicAccountError."""
    reason = account_error_reason(exc)
    if reason:
        raise AnthropicAccountError(
            f"Claude {operation} failed: {reason}. No later Claude call can succeed, so the run stops "
            f"here instead of spending more Cohere calls. Original error: {exc}"
        ) from exc
