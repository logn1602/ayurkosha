"""Tests for src/generation/safety.py pure logic (no API calls).

The contraindication retrieval path (semantic_search) needs the live
Pinecone/Cohere APIs and is exercised by the end-to-end /query run rather than
here — these tests cover only the deterministic helpers.

Run: python -m pytest tests/test_safety.py
"""

import json

import pytest

from src.generation import safety
from src.generation.safety import (
    _PRACTITIONER_DISCLAIMER,
    _relevant_sentences,
    apply_safety_checks,
    find_mentioned_herbs,
)


def test_find_mentioned_herbs_detects_known_variant():
    # "Amla" is a Hindi name for Amalaki -> the plant is detected and reported
    # by its canonical (Sanskrit) display name, not the raw variant.
    herbs = find_mentioned_herbs("Amla is a rich source of vitamin C.")
    assert any("amalaki" in h.lower() for h in herbs)


def test_find_mentioned_herbs_case_insensitive():
    herbs = find_mentioned_herbs("ashwagandha supports vitality")
    assert any("ashwagandha" in h.lower() for h in herbs)


def test_find_mentioned_herbs_none_for_unrelated_text():
    assert find_mentioned_herbs("This text mentions no herbs at all.") == []


def test_find_mentioned_herbs_dedupes_variants_of_same_plant():
    # Two names for the same plant collapse to one entry (the fix for the
    # old "many entries per herb" explosion).
    herbs = find_mentioned_herbs("Ashwagandha, also called Withania somnifera.")
    assert sum("ashwagandha" in h.lower() for h in herbs) == 1


def test_find_mentioned_herbs_ignores_short_variant_fragments():
    # Short variants (< 4 chars) are not used as triggers, and whole-word
    # matching prevents substring false positives.
    assert find_mentioned_herbs("The label was unrelated and generic.") == []


def test_relevant_sentences_picks_safety_keyword_sentences():
    text = ("It is generally well tolerated. It is contraindicated in pregnancy. "
            "It tastes bitter.")
    hits = _relevant_sentences(text)
    assert any("contraindicated" in s for s in hits)
    assert not any("tastes bitter" in s for s in hits)


def test_apply_safety_checks_appends_disclaimer_when_missing():
    # No herbs mentioned -> no retrieval; disclaimer must still be appended.
    out = apply_safety_checks("A generic answer with no herb names.", [])
    assert _PRACTITIONER_DISCLAIMER in out


def test_apply_safety_checks_does_not_duplicate_disclaimer():
    answer = f"Some answer. {_PRACTITIONER_DISCLAIMER}"
    out = apply_safety_checks(answer, [])
    assert out.count(_PRACTITIONER_DISCLAIMER) == 1


def test_apply_safety_checks_flags_rasa_shastra_from_sources():
    answer = "Take this bhasma preparation daily."
    out = apply_safety_checks(answer, [])
    assert "expert preparation and supervision" in out


# ── spelling-insensitive herb matching ───────────────────────────────

@pytest.mark.parametrize("spelling", [
    "Ashwagandha", "Asvagandha", "Ashvagandha", "Aśvagandhā", "AŚVAGANDHĀ", "Hayagandha",
])
def test_find_mentioned_herbs_matches_every_spelling(spelling):
    # Popular, folded IAST, IAST and the Pharmacopoeia's Sanskrit synonym.
    assert find_mentioned_herbs(f"{spelling} is a Rasayana.") == ["Ashwagandha"]


@pytest.mark.parametrize("iast, display", [
    ("Śatāvarī", "Shatavari"), ("Guḍūcī", "Guduchi"), ("Pippalī", "Pippali"),
    ("Haridrā", "Haridra"), ("Gokṣura", "Gokshura"), ("Mañjiṣṭhā", "Manjistha"),
    ("Śuṇṭhī", "Shunthi"), ("Vacā", "Vacha"), ("Bhṛṅgarāja", "Bhringaraja"),
])
def test_find_mentioned_herbs_matches_pharmacopoeia_iast(iast, display):
    # Monograph titles as the Pharmacopoeia writes them.
    assert display in find_mentioned_herbs(f"{iast} (Root)")


_IAST_STYLE = (("sh", "ś"), ("ch", "c"), ("w", "v"), ("ee", "ī"), ("oo", "ū"), ("aa", "ā"))


def _iast_style(name: str) -> str:
    out = name.lower()
    for popular, iast in _IAST_STYLE:
        out = out.replace(popular, iast)
    return out


def test_every_herb_is_found_in_iast_style_spelling():
    # For all herbs: each Sanskrit/Hindi trigger name, respelled the way IAST
    # writes those sounds, still names its plant.
    with open(safety.HERB_SYNONYMS_PATH, encoding="utf-8") as f:
        herbs = json.load(f)
    misses = []
    for key, entry in herbs.items():
        display = (entry.get("sanskrit") or [key])[0]
        for name in (entry.get("sanskrit") or []) + (entry.get("hindi") or []):
            if len(name) < safety._MIN_VARIANT_LEN:
                continue
            if display not in find_mentioned_herbs(f"Use {_iast_style(name)} daily."):
                misses.append(f"{name} -> {_iast_style(name)}")
    assert misses == []


def test_find_mentioned_herbs_whole_word_after_folding():
    # "Amla" is a herb name; "Amlapitta" (hyperacidity) is not.
    assert find_mentioned_herbs("Amlapitta is hyperacidity.") == []


def test_find_mentioned_herbs_leaves_english_words_alone():
    # English words get no romanization key, so none folds onto a herb name.
    assert find_mentioned_herbs("The ship reached the shore with wine and food.") == []


API_P41 = {"citation": "Ayurvedic Pharmacopoeia of India", "page": 41.0}


def test_contraindication_sentence_in_iast_names_the_herb(monkeypatch):
    from src.retrieval import semantic

    monkeypatch.setattr(semantic, "semantic_search", lambda *a, **k: [
        {"text": "It tastes bitter. Aśvagandhā is contraindicated in pregnancy.", "metadata": API_P41}])
    entry = next(e for e in safety._load_herb_entries() if e["display"] == "Ashwagandha")
    assert safety._herb_contraindications(entry, set()) == [
        "Aśvagandhā is contraindicated in pregnancy. (Ayurvedic Pharmacopoeia of India, p. 41)"]


def test_contraindication_sentence_must_name_the_herb(monkeypatch):
    from src.retrieval import semantic

    monkeypatch.setattr(semantic, "semantic_search", lambda *a, **k: [
        {"text": "Bhallātaka is contraindicated in pregnancy."}])
    entry = next(e for e in safety._load_herb_entries() if e["display"] == "Ashwagandha")
    assert safety._herb_contraindications(entry, set()) == []


# ── every Safety Note shows its source ───────────────────────────────

@pytest.mark.parametrize("meta, label", [
    ({"citation": "Ayurvedic Pharmacopoeia of India", "page": 41.0}, "Ayurvedic Pharmacopoeia of India, p. 41"),
    ({"text_name": "Sushruta Samhita", "page": 212}, "Sushruta Samhita, p. 212"),
    ({"source": "api_all_volume.pdf"}, "api_all_volume.pdf"),
    ({}, "source not recorded"),
])
def test_source_label(meta, label):
    assert safety._source_label(meta) == label


def test_safety_note_line_ends_with_document_and_page(monkeypatch):
    from src.retrieval import semantic

    monkeypatch.setattr(semantic, "semantic_search", lambda *a, **k: [
        {"text": "Aśvagandhā is contraindicated in pregnancy.", "metadata": API_P41}])
    out = apply_safety_checks("Ashwagandha is Balya 【1】.", [])
    assert ("Safety Notes:\n- Ashwagandha: Aśvagandhā is contraindicated in pregnancy. "
            "(Ayurvedic Pharmacopoeia of India, p. 41)") in out


def test_truncated_note_keeps_its_label(monkeypatch):
    from src.retrieval import semantic

    long = "Aśvagandhā is contraindicated in pregnancy " + "and in many other states " * 20 + "."
    monkeypatch.setattr(semantic, "semantic_search", lambda *a, **k: [{"text": long, "metadata": API_P41}])
    entry = next(e for e in safety._load_herb_entries() if e["display"] == "Ashwagandha")
    (note,) = safety._herb_contraindications(entry, set())
    assert note.endswith("… (Ayurvedic Pharmacopoeia of India, p. 41)")


def test_rasa_shastra_warning_is_labeled_as_standard_text():
    out = apply_safety_checks("Take this bhasma preparation daily.", [])
    assert ("expert preparation and supervision. "
            "(standard AyurKosha warning, not from the sources)") in out
