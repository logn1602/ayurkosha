"""
AyurKosha: per-run eval log
Writes one log file beside each run's results (``eval_<ts>_<config>.log``) with
every warning from any library, every retry, every skipped rerank, the retries
that later succeeded, and a line per Cohere request and per question, so a
run's API calls and failures can be read back afterwards. A resumed run
appends to the same file.

The console shows the same lines it would without the log: while a run is
being logged the ``src`` loggers are opened to INFO for the file, and a filter
on the console handlers drops what they would not have shown before.

Every line is redacted before it is written, tracebacks included, since the
log is committed with its run: the configured Cohere, Pinecone and LLM API
keys wherever they appear, anything shaped like one of those keys, and the
value of any auth header or api_key field. The home folder is shortened to ~.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from src.utils.redact import redact

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# INFO lines kept in the log: run and question markers, each Cohere rerank and
# embed request, and retries that succeeded. Warnings and errors are always kept.
INFO_LOGGERS = frozenset({
    "src.evaluation.run_eval",
    "src.reranking.cohere_rerank",
    "src.ingestion.embedder",
    "src.ingestion.pinecone_store",
})


class RedactingFormatter(logging.Formatter):
    """Formats a record, traceback included, then redacts the whole line."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


class _RunLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING or (
            record.levelno >= logging.INFO and record.name in INFO_LOGGERS)


class _ConsoleGuard(logging.Filter):
    """Drop ``src`` records a console handler only receives because the run log lowered the level."""

    def __init__(self, src_level: int):
        super().__init__()
        self.src_level = src_level

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name != "src" and not record.name.startswith("src."):
            return True
        logger = logging.getLogger(record.name)
        while logger is not None and logger.name != "src":
            if logger.level:                     # an explicit level of its own: unchanged by the run log
                return record.levelno >= logger.level
            logger = logger.parent
        return record.levelno >= self.src_level


@contextmanager
def capture(path: str | Path) -> Iterator[Path]:
    """Append this run's warnings, retries, skips and API call lines to ``path``."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, mode="a", encoding="utf-8")
    handler.setLevel(logging.INFO)
    handler.setFormatter(RedactingFormatter(LOG_FORMAT))
    handler.addFilter(_RunLogFilter())

    root, src = logging.getLogger(), logging.getLogger("src")
    old_level, src_effective = src.level, src.getEffectiveLevel()
    # With no handlers configured, Python prints warnings through its last-resort
    # handler; once the log handler is on the root that stops, so add it for the run.
    stand_in = logging.lastResort if not root.handlers and logging.lastResort else None
    if stand_in is not None:
        root.addHandler(stand_in)
    guarded = []
    if src_effective > logging.INFO:
        guard = _ConsoleGuard(src_effective)
        for h in root.handlers:
            h.addFilter(guard)
            guarded.append((h, guard))
        src.setLevel(logging.INFO)
    root.addHandler(handler)
    try:
        yield path
    finally:
        root.removeHandler(handler)
        handler.close()
        if stand_in is not None:
            root.removeHandler(stand_in)
        src.setLevel(old_level)
        for h, guard in guarded:
            h.removeFilter(guard)
