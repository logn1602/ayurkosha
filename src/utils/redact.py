"""
AyurKosha: redaction of secrets in text that gets written to disk
Used for the per-run eval log (src/evaluation/run_log.py) and for the error
text a run saves in its results and trace (rerank skips, generation and judge
failures, a run that stopped), since both are committed with the run.

Replaces with [REDACTED]: the configured Cohere, Pinecone and LLM API keys
wherever they appear; anything shaped like one of those keys; and the value of
any auth header or key field. Shortens the home folder to ~.
"""

from __future__ import annotations

import re
from pathlib import Path

from config.settings import settings

REDACTED = "[REDACTED]"
KEY_SETTINGS = ("cohere_api_key", "pinecone_api_key", "anthropic_api_key")

# Shapes of the three services' keys, for keys the settings don't hold (an old
# or another account's key quoted back in an error).
_KEY_PATTERNS = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"),                       # LLM API key
    re.compile(r"pcsk_[A-Za-z0-9_]{16,}"),                          # Pinecone (current format)
    re.compile(r"(?<![A-Za-z0-9_\-])[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
               r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}(?![A-Za-z0-9_\-])"),  # Pinecone (older, UUID-shaped)
    # Cohere: 40 letters and digits, with upper case, lower case and a digit
    # (so a lower-case 40-hex git hash is left alone).
    re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9]{0,39}[A-Z])(?=[A-Za-z0-9]{0,39}[a-z])"
               r"(?=[A-Za-z0-9]{0,39}[0-9])[A-Za-z0-9]{40}(?![A-Za-z0-9])"),
)
# The value after an auth header or key field name: "Authorization: Bearer x",
# 'api-key': 'x', x-api-key=x, "token": "x", api_key=x.
_FIELD_PATTERN = re.compile(
    r"(?i)((?:proxy-)?authorization|x-api-key|api[-_ ]?key|api[-_ ]?token|access[-_ ]?token|token|"
    r"cohere_api_key|pinecone_api_key|anthropic_api_key)"
    r"([\"']?\s*[:=]\s*[\"']?)((?:bearer|basic|token)\s+)?(?!\[REDACTED\]|(?:bearer|basic|token)\b)([^\s\"',;}\]]+)")


def redact(text: str) -> str:
    """``text`` with keys and auth values replaced by [REDACTED], and the home folder by ~."""
    for name in KEY_SETTINGS:
        value = (getattr(settings, name, "") or "").strip()
        if len(value) >= 8:
            text = text.replace(value, REDACTED)
    text = _FIELD_PATTERN.sub(lambda m: f"{m.group(1)}{m.group(2)}{m.group(3) or ''}{REDACTED}", text)
    for pattern in _KEY_PATTERNS:
        text = pattern.sub(REDACTED, text)
    home = str(Path.home())
    if len(home) > 1:
        text = text.replace(home, "~")
    return text
