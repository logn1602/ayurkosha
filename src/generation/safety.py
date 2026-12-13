"""
AyurKosha — Safety and Contraindication Layer
Ensures every answer includes relevant safety information.

Runs after generation + citation verification. Two guarantees are always
enforced: the practitioner-guidance disclaimer, and a Rasa Shastra
(mineral/metallic preparation) supervision warning when such preparations are
mentioned. On top of that, it makes a best-effort attempt to surface
*herb-specific* contraindications from the corpus.

Precision matters here more than recall: a wall of loosely-related
"contraindication" text (procedure contraindications for vamana/vasti, OCR
noise, the same passage repeated per herb) is worse than nothing. So the
contraindication pass is deliberately conservative — it de-duplicates herbs to
one entry per plant, caps how many it looks up, and keeps a retrieved sentence
only when it carries a safety keyword *and* names the herb in question,
de-duplicating sentences globally. Herbs with no herb-specific hit contribute
no line at all; the mandatory disclaimers carry the baseline safety load.

Each Safety Note ends with the document and page it came from. These pages are
found by a separate lookup and are often not among the answer's cited sources,
so the label is how a reader checks the note.

Fails safe: a failed lookup for one herb is logged and skipped; it never
blocks the rest of the answer.

Build this in: Phase 4, Step 7
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
HERB_SYNONYMS_PATH = PROJECT_ROOT / "data" / "synonyms" / "herb_synonyms.json"

_VARIANT_KEYS = ("sanskrit", "latin", "hindi", "english", "ayurvedic", "modern")

_SAFETY_KEYWORDS = (
    "contraindicat", "caution", "avoid", "pregnan", "toxic",
    "interact", "overdose", "side effect", "adverse",
)
_RASA_SHASTRA_KEYWORDS = ("rasa shastra", "bhasma", "parad", "mercury")

# Minimum length for a herb-name variant to be used as a match trigger — short
# variants ("Bel", "Ela") produce too many false positives.
_MIN_VARIANT_LEN = 4
# Herb names that are also common words in this corpus: Kushtha and Kushta
# (skin disease), Twak (skin), Vasa (fat), Bala (strength), Amla (sour taste),
# Pathya (wholesome diet), Krishna (black; a name of both Pippali and Maricha),
# Vahni (fire, often digestive fire; a name of Chitraka). They stay in the
# synonym file for BM25, but on their own they don't start a safety lookup; the
# herb is still found through its other names (Saussurea lappa, Cinnamon,
# Vasaka, Sida cordifolia, Amalaki, Haritaki, Piper longum, Piper nigrum,
# Chitraka).
_NOT_TRIGGER_NAMES = ("Kushtha", "Kushta", "Twak", "Vasa", "Bala", "Amla", "Pathya",
                      "Krishna", "Vahni")
# Cap on herbs looked up per answer, and on note length, to keep the safety
# section tight and the Cohere cost bounded.
_MAX_HERBS_LOOKED_UP = 6
_MAX_NOTE_CHARS = 220

_RASA_SHASTRA_WARNING = (
    "Rasa Shastra (mineral/metallic) preparations mentioned above require "
    "expert preparation and supervision."
)
# Label for the Rasa Shastra warning, which is AyurKosha's own text.
_STANDARD_WARNING_LABEL = "standard AyurKosha warning, not from the sources"
_NO_SOURCE_LABEL = "source not recorded"

_PRACTITIONER_DISCLAIMER = (
    "This information is for educational and clinical reference purposes. "
    "Ayurvedic treatments should be administered under qualified "
    "practitioner (Vaidya) guidance."
)

# Cached herb entries: one per plant, with a display name + all name variants.
_herb_entries: list[dict[str, Any]] | None = None


def _load_herb_entries() -> list[dict[str, Any]]:
    """Return one entry per herb: {"display", "variants", "match_variants"}.

    ``variants`` is every name, in its spelling-insensitive ``_match_form``,
    for sentence-level relevance; ``match_variants`` is the subset whose name
    is long enough (>= _MIN_VARIANT_LEN) to use as a whole-word trigger when
    scanning an answer, minus the common words in _NOT_TRIGGER_NAMES.
    Grouping by plant here is what collapses the old "30 entries for ~6
    herbs" explosion.
    """
    global _herb_entries
    if _herb_entries is not None:
        return _herb_entries

    if not HERB_SYNONYMS_PATH.exists():
        logger.warning("Herb synonym file not found at %s; safety herb "
                       "detection disabled.", HERB_SYNONYMS_PATH)
        _herb_entries = []
        return _herb_entries

    try:
        with open(HERB_SYNONYMS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        logger.error("Failed to read herb synonym file: %s", exc)
        _herb_entries = []
        return _herb_entries

    not_trigger = {_match_form(n) for n in _NOT_TRIGGER_NAMES}
    entries: list[dict[str, Any]] = []
    for key, entry in data.items():
        if not isinstance(entry, dict):
            continue
        names: list[str] = []
        for vk in _VARIANT_KEYS:
            for value in entry.get(vk) or []:
                if isinstance(value, str) and value.strip():
                    names.append(value.strip())
        if not names:
            continue
        # Display name: prefer the first Sanskrit name, else the JSON key.
        sanskrit = entry.get("sanskrit") or []
        display = sanskrit[0] if sanskrit else key.replace("_", " ").title()
        forms = {n: _match_form(n) for n in names}
        variants = {f for f in forms.values() if f}
        match_variants = {f for n, f in forms.items()
                          if f and len(n) >= _MIN_VARIANT_LEN and f not in not_trigger}
        entries.append({
            "display": display,
            "variants": frozenset(variants),
            "match_variants": frozenset(match_variants),
        })

    _herb_entries = entries
    return _herb_entries


def mentioned_herb_entries(answer: str) -> list[dict[str, Any]]:
    """Herb entries (one per plant) named in the answer, in any spelling.

    Whole-word: a name must match a full run of words in the answer's
    ``_match_form``, so "Haritaki" is found but "Haritakyadi" is not.
    """
    padded = f" {_match_form(answer)} "
    return [e for e in _load_herb_entries()
            if any(f" {v} " in padded for v in e["match_variants"])]


def find_mentioned_herbs(answer: str) -> list[str]:
    """Display names of herbs mentioned in the answer (deduped, one per plant).

    Backwards-compatible thin wrapper over mentioned_herb_entries — returns the
    canonical display name for each detected plant.
    """
    return [e["display"] for e in mentioned_herb_entries(answer)]


_WORD_RE = re.compile(r"\S+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _match_form(text: str) -> str:
    """Spelling-insensitive form of ``text`` for matching herb names.

    Diacritics are folded, the text is lowercased and split into words, and
    each Sanskrit-like word is replaced by its romanization key, as the BM25
    tokenizer does. So "Aśvagandhā", "Asvagandha", "Ashvagandha" and
    "Ashwagandha" all become "asvagandha", and "Śatāvarī" matches
    "Shatavari". Common English words keep their spelling (see
    synonym_loader.wants_romanization_key). Words are joined by single spaces.
    """
    from src.ingestion.synonym_loader import wants_romanization_key
    from src.ingestion.text_cleanup import fold_diacritics
    from src.utils.transliterate import romanization_key

    words: list[str] = []
    for raw in _WORD_RE.findall(text):
        has_diacritics = not raw.isascii()
        for token in _TOKEN_RE.findall(fold_diacritics(raw).lower()):
            key = romanization_key(token)
            if key != token and wants_romanization_key(
                    token, frozenset({token}) if has_diacritics else frozenset(), key):
                token = key
            words.append(token)
    return " ".join(words)


def _relevant_sentences(text: str) -> list[str]:
    """Return sentences from `text` mentioning a safety keyword."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences
            if any(kw in s.lower() for kw in _SAFETY_KEYWORDS)]


def _source_label(meta: dict[str, Any]) -> str:
    """Document and page of a retrieved chunk, e.g. "Ayurvedic Pharmacopoeia of India, p. 40"."""
    if not meta:
        return _NO_SOURCE_LABEL
    from src.context.builder import document_label

    page = meta.get("page")
    if isinstance(page, float) and page.is_integer():  # Pinecone returns numbers as floats
        page = int(page)
    document = document_label(meta)
    return f"{document}, p. {page}" if page not in (None, "") else document


def _herb_contraindications(
    entry: dict[str, Any],
    seen: set[str],
) -> list[str]:
    """Best-effort herb-specific contraindication sentences for one herb.

    Keeps a sentence only when it carries a safety keyword AND names the herb
    (via one of its variants), so generic procedure-contraindication passages
    are filtered out. De-duplicates against `seen` (shared across herbs) so the
    same OCR passage isn't repeated, and truncates long OCR runs. Each note
    ends with its document and page in parentheses.
    """
    display = entry["display"]
    try:
        from src.retrieval.semantic import semantic_search

        results = semantic_search(f"{display} contraindications safety precautions", top_n=3)
    except Exception as exc:  # noqa: BLE001 — never let a safety lookup break the answer
        logger.warning("Contraindication lookup failed for %s: %s", display, exc)
        return []

    variants = entry["variants"]
    notes: list[str] = []
    for r in results:
        for sentence in _relevant_sentences(r.get("text", "")):
            low = sentence.lower()
            # Must actually name this herb (in any spelling), which filters
            # procedure/OCR noise.
            form = _match_form(sentence)
            if not any(v in form for v in variants):
                continue
            norm = " ".join(low.split())
            if norm in seen:
                continue
            seen.add(norm)
            note = sentence if len(sentence) <= _MAX_NOTE_CHARS else sentence[:_MAX_NOTE_CHARS].rstrip() + "…"
            notes.append(f"{note} ({_source_label(r.get('metadata') or {})})")
            break  # one solid sentence per herb is enough
        if notes:
            break
    return notes


def apply_safety_checks(answer: str, sources: list[dict[str, Any]]) -> str:
    """Append herb safety notes and mandatory disclosures to a generated answer.

    Args:
        answer: The (citation-verified) generated answer text.
        sources: The sources used to generate the answer (from
            src/context/builder.py) — scanned alongside the answer for Rasa
            Shastra keywords.

    Returns:
        `answer` with a "Safety Notes" section appended when herb-specific
        contraindications were found, each labeled with its document and page,
        plus any missing mandatory disclosures.
    """
    seen: set[str] = set()
    safety_lines: list[str] = []
    for entry in mentioned_herb_entries(answer)[:_MAX_HERBS_LOOKED_UP]:
        for note in _herb_contraindications(entry, seen):
            safety_lines.append(f"- {entry['display']}: {note}")

    combined_text = answer + " " + " ".join(s.get("document", "") for s in sources)
    if any(kw in combined_text.lower() for kw in _RASA_SHASTRA_KEYWORDS):
        safety_lines.append(f"- {_RASA_SHASTRA_WARNING} ({_STANDARD_WARNING_LABEL})")

    result = answer
    if safety_lines:
        result += "\n\nSafety Notes:\n" + "\n".join(safety_lines)

    if _PRACTITIONER_DISCLAIMER not in result:
        result += f"\n\n{_PRACTITIONER_DISCLAIMER}"

    return result
