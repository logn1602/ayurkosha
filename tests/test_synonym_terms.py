"""Herb synonyms must be names of the plant, not common words in the corpus.

data/synonyms/herb_synonyms.json feeds BM25 synonym expansion and the safety
layer's herb detection. A variant like "Tikta" (bitter taste) made every
answer that mentions bitterness look like it named Katuki, and expanded
"tikta" to Katuki's names in BM25. These tests keep such words out.

Run: python -m pytest tests/test_synonym_terms.py
"""

import json
import sys
from pathlib import Path

import pytest

from src.generation import safety
from src.generation.safety import _match_form
from src.ingestion.synonym_loader import get_synonyms, wants_romanization_key

ROOT = Path(__file__).resolve().parents[1]

# Common terms in the corpus: rasa, guna, virya and vipaka words, doshas and
# other concepts, actions, and adjectives.
_GENERIC_TERMS = """
Madhura Amla Lavana Katu Tikta Kashaya
Guru Laghu Snigdha Ruksha Sheeta Ushna Manda Tikshna Sthira Sara Mridu Kathina
Vishada Picchila Shlakshna Khara Sukshma Sthula Sandra Drava Chala
Vata Pitta Kapha Agni Ama Ojas Arishta Dosha Dhatu Mala Srotas Rasa Virya Vipaka
Krimighna Deepani Deepana Pachana Shophaghni Jantunashana Deepya Rasayana Balya
Vrishya Medhya Grahi Bhedana Lekhana
Krishna Shveta Rakta Kshudra Vayastha Sulabha Vishwa
Kushtha Kushta Twak Vasa Bala Pathya Vahni
""".split()

# Words above that are still a herb name, and the entries each may name.
# All but "Vishwa" stay for BM25 but are excluded from safety triggers
# (safety._NOT_TRIGGER_NAMES): six main names of their plant, the spelling
# "Kushta", "Krishna", which the Pharmacopoeia lists for both Pippali and
# Maricha, and "Vahni" (fire) for Chitraka. "Vishwa" is a name of Shunthi in
# the corpus and stays a trigger for it.
_ALLOWED = {
    "Amla": {"amalaki"}, "Pathya": {"haritaki"}, "Vasa": {"vasa"}, "Bala": {"bala"},
    "Twak": {"twak"}, "Kushtha": {"kushtha"}, "Kushta": {"kushtha"},
    "Krishna": {"pippali", "maricha"}, "Vahni": {"chitraka"},
    "Vishwa": {"shunthi"},
}


def _herb_names(entry: dict) -> list[str]:
    return [n for field in safety._VARIANT_KEYS for n in entry.get(field) or []]


def _herbs() -> dict:
    with open(safety.HERB_SYNONYMS_PATH, encoding="utf-8") as f:
        return json.load(f)


def test_no_herb_name_is_a_generic_term():
    generic = {_match_form(t): t for t in _GENERIC_TERMS}
    found = []
    for key, entry in _herbs().items():
        for name in _herb_names(entry):
            term = generic.get(_match_form(name))
            if term and key not in _ALLOWED.get(term, ()):
                found.append(f"{key}: {name} ({term})")
    assert found == []


def test_allowed_generic_names_are_safety_exclusions_except_vishwa():
    assert set(safety._NOT_TRIGGER_NAMES) == set(_ALLOWED) - {"Vishwa"}


def test_builder_reproduces_the_synonym_files():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_synonyms

    assert build_synonyms.build_herb_synonyms() == _herbs()
    with open(ROOT / "data" / "synonyms" / "disease_synonyms.json", encoding="utf-8") as f:
        assert build_synonyms.build_disease_synonyms() == json.load(f)


# ── BM25 expansion ───────────────────────────────────────────────────

@pytest.mark.parametrize("word, herb_name", [
    ("tikta", "Katuki"), ("agni", "Chitraka"),
    ("arishta", "Nimba"), ("sthira", "Shalaparni"), ("deepani", "Methika"),
    ("vayastha", "Amalaki"), ("sulabha", "Tulsi"), ("kshudra", "Kantakari"),
])
def test_generic_word_no_longer_expands_to_a_herb(word, herb_name):
    assert herb_name not in get_synonyms(word)


@pytest.mark.parametrize("herb, word", [("katuki", "Tikta"), ("chitraka", "Agni"), ("vidanga", "Krimighna")])
def test_herb_no_longer_expands_to_a_generic_word(herb, word):
    assert word not in get_synonyms(herb)


def test_vishwa_expands_to_shunthi_not_ativisha():
    synonyms = get_synonyms("vishwa")
    assert "Shunthi" in synonyms
    assert "Ativisha" not in synonyms
    assert "Vishwa" not in get_synonyms("ativisha")


def test_krishna_still_expands_to_pippali_and_maricha():
    # A name of both in the Pharmacopoeia, so BM25 keeps it (safety doesn't).
    synonyms = get_synonyms("krishna")
    assert {"Pippali", "Maricha"} <= synonyms


def test_krishna_keeps_its_romanization_key():
    # Also an English word, but a dictionary Sanskrit term, so "krishna" matches "kṛṣṇa".
    assert wants_romanization_key("krishna")
    assert _match_form("Krishna") == _match_form("kṛṣṇa")
