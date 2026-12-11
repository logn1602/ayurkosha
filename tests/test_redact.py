"""Tests for src/utils/redact.py and the redacting run-log formatter (src/evaluation/run_log.py).

Fake keys are assembled at runtime so no key-shaped literal sits in the source.

Run: python -m pytest tests/test_redact.py
"""

import logging
from pathlib import Path

import pytest

from config.settings import settings
from src.evaluation import run_log
from src.utils.redact import REDACTED, redact

FAKE_COHERE = "Fk3" + "Q" * 18 + "z" * 18 + "9"            # 40 letters and digits, mixed case
FAKE_PINECONE = "pc" + "sk_" + "2Ab" + "C" * 20 + "_" + "d" * 20
FAKE_PINECONE_OLD = "1b4e28ba" + "-2fa1-11d2-883f-" + "0016d3cca427"
FAKE_LLM_KEY = "sk-" + "ant-" + "api03-" + "Zx" * 20 + "-AA"


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setattr(settings, "cohere_api_key", FAKE_COHERE)
    monkeypatch.setattr(settings, "pinecone_api_key", FAKE_PINECONE)
    monkeypatch.setattr(settings, "anthropic_api_key", FAKE_LLM_KEY)


@pytest.mark.parametrize("key", [FAKE_COHERE, FAKE_PINECONE, FAKE_LLM_KEY])
def test_configured_keys_are_redacted_anywhere(keys, key):
    out = redact(f"status_code: 401, body: invalid api token {key} (key={key[:4]}...)")
    assert key not in out and REDACTED in out


@pytest.mark.parametrize("key", [FAKE_COHERE, FAKE_PINECONE, FAKE_PINECONE_OLD, FAKE_LLM_KEY])
def test_key_shapes_are_redacted_without_the_settings(monkeypatch, key):
    for name in ("cohere_api_key", "pinecone_api_key", "anthropic_api_key"):
        monkeypatch.setattr(settings, name, "")
    out = redact(f"the key {key} was rejected")
    assert key not in out and out == f"the key {REDACTED} was rejected"


@pytest.mark.parametrize("text, kept", [
    ("Authorization: Bearer abc.def-123", "Authorization: Bearer "),
    ("{'authorization': 'Bearer abc123'}", "{'authorization': 'Bearer "),
    ('{"Api-Key": "s3cr3t"}', '{"Api-Key": "'),
    ("x-api-key=s3cr3t&q=1", "x-api-key="),
    ("headers={'X-API-KEY': 's3cr3t'}", "headers={'X-API-KEY': '"),
    ("COHERE_API_KEY=s3cr3t", "COHERE_API_KEY="),
    ("Proxy-Authorization: Basic dXNlcjpwYXNz", "Proxy-Authorization: Basic "),
])
def test_auth_header_and_key_field_values_are_redacted(text, kept):
    out = redact(text)
    assert out.startswith(kept + REDACTED) and "s3cr3t" not in out and "abc" not in out


def test_redaction_is_idempotent(keys):
    text = f"Authorization: Bearer {FAKE_COHERE}; key {FAKE_LLM_KEY}"
    once = redact(text)
    assert once == f"Authorization: Bearer {REDACTED}; key {REDACTED}" == redact(once)


@pytest.mark.parametrize("text", [
    "Cohere rerank: 100 candidates -> top 15.",
    "Question eval_030 (30 of 30 this session).",
    "chunk api_all_volume_pdf_227_P0_C1, parent ashtanga_hridaya_vidyanath_illustrated_pdf_94_P0",
    "commit 0123456789abcdef0123456789abcdef01234567",           # lower-case hex: a git hash, not a key
    "labels sha256 45cfb9880941a9ac15991d0210f671017018d77c564b85f2be336a9370653b73",
    "Rerank SKIPPED: Cohere rerank failed after 1 attempt(s) (API error: invalid api token)",
    "Throttling embeddings: 9000 tok used in last 60s; tokens left 1000",
])
def test_ordinary_log_lines_are_left_alone(text):
    assert redact(text) == text


def test_home_folder_is_shortened():
    assert redact(f"Saved to {Path.home()}/x/run.json") == "Saved to ~/x/run.json"


def test_run_log_redacts_messages_and_tracebacks(keys, tmp_path):
    log = tmp_path / "run.log"
    logger = logging.getLogger("src.evaluation.run_eval")
    with run_log.capture(log):
        logger.warning("Cohere rerank failed (status_code: 401, body: invalid api token %s)", FAKE_COHERE)
        try:
            raise RuntimeError(f"Pinecone 401 for key {FAKE_PINECONE} with Authorization: Bearer {FAKE_LLM_KEY}")
        except RuntimeError:
            logger.exception("Run stopped")
    text = log.read_text(encoding="utf-8")
    for key in (FAKE_COHERE, FAKE_PINECONE, FAKE_LLM_KEY):
        assert key not in text
    assert text.count(REDACTED) >= 4 and "Traceback" in text and "Run stopped" in text


def test_committed_run_logs_hold_nothing_to_redact():
    """Logs are written redacted, so redacting a committed one again must change nothing."""
    import subprocess
    root = Path(__file__).resolve().parents[1]
    listed = subprocess.run(["git", "ls-files", "*.log"], cwd=root, capture_output=True, text=True)
    if listed.returncode:
        pytest.skip("not a git checkout")
    for name in filter(None, listed.stdout.splitlines()):
        for n, line in enumerate((root / name).read_text(encoding="utf-8").splitlines(), start=1):
            assert redact(line) == line, f"{name}:{n} holds a key, an auth value or a home path"
