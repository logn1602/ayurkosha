"""Tests for keeping uncited text out of the answer body.

Covers src/generation/citation_verify.enforce_cited_body and its wiring into
generation, the /query pipeline and the eval. Every LLM, Cohere and
Pinecone call is replaced by a fake: nothing here spends API credit.

Run: python -m pytest tests/test_cited_body.py
"""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.generation import generator
from src.generation.citation_verify import (
    GENERAL_GUIDANCE_HEADING,
    enforce_cited_body,
    verify_citations,
)
from src.generation.prompts import AYURKOSHA_SYSTEM_PROMPT
from src.generation.safety import _PRACTITIONER_DISCLAIMER, apply_safety_checks

DISCLAIMER_AS_PROMPTED = (
    "This information is for educational and clinical reference purposes.\n"
    "   Ayurvedic treatments should be administered under qualified\n"
    "   practitioner (Vaidya) guidance."
)

# The failure being fixed: the model adds a safety caution the cited page
# doesn't contain, inline in the body, and an uncited general remark.
RESPONSE_INLINE_CAUTION = f"""Ashwagandha (*Withania somnifera*) has the following properties 【1】:

| Property | Value |
|---|---|
| **Rasa** (taste) | Tikta (bitter), Kaṣāya (astringent) |
| **Guṇa** (quality) | Laghu (light) |
| **Vīrya** (potency) | Uṣṇa (hot) |
| **Vipāka** (post-digestive effect) | Madhura (sweet) |

【1】*(Ayurvedic Pharmacopoeia of India, p. 40)*

Ashwagandha is described as **Vātakaphāpaha** (pacifies Vāta and Kapha Dosha), **Balya** (strengthens) and **Rasāyana** (rejuvenative). 【1】 It should be avoided during pregnancy and used with caution alongside thyroid medication. It is one of the best-known adaptogens in the world.

**Sources Used:**
- 【1】 Ayurvedic Pharmacopoeia of India, p. 40

{DISCLAIMER_AS_PROMPTED}"""

# The same answer written the way the new prompt asks.
RESPONSE_COMPLIANT = f"""Ashwagandha is described as **Balya** (strengthens) and **Rasāyana** (rejuvenative). 【1】

**Sources Used:**
- 【1】 Ayurvedic Pharmacopoeia of India, p. 40

**General guidance (not from the cited sources):**
- Avoid during pregnancy unless a practitioner advises otherwise.

{DISCLAIMER_AS_PROMPTED}"""


def _sources(n):
    return [{"citation_number": i, "document": f"doc-{i}", "page": i, "heading": None}
            for i in range(1, n + 1)]


def _body(answer):
    """The answer up to the General guidance section and disclaimer."""
    body = answer.split(GENERAL_GUIDANCE_HEADING)[0]
    return body.replace(_PRACTITIONER_DISCLAIMER, "").strip()


def _uncited_prose(body):
    """Body lines that aren't headings, tables or marker-only lines and carry no 【N】."""
    out = []
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith("|") or re.fullmatch(r"\*\*[^*]+\*\*:?", s):
            continue
        if not re.search(r"【\d+】", s):
            out.append(s)
    return out


# ── enforce_cited_body on its own ────────────────────────────────────

def test_inline_caution_moves_to_labeled_section():
    out = enforce_cited_body(RESPONSE_INLINE_CAUTION)
    caution = ("It should be avoided during pregnancy and used with caution "
               "alongside thyroid medication.")
    assert out["moved_to_guidance"] == [caution]
    assert caution not in _body(out["answer"])
    assert f"{GENERAL_GUIDANCE_HEADING}\n- {caution}" in out["answer"]


def test_uncited_non_safety_claim_is_removed_and_reported():
    out = enforce_cited_body(RESPONSE_INLINE_CAUTION)
    remark = "It is one of the best-known adaptogens in the world."
    assert out["removed_uncited"] == [remark]
    assert remark not in out["answer"]


def test_cited_content_survives_unchanged():
    out = enforce_cited_body(RESPONSE_INLINE_CAUTION)
    body = _body(out["answer"])
    assert "| **Vipāka** (post-digestive effect) | Madhura (sweet) |" in body   # cited by the line below
    assert "【1】*(Ayurvedic Pharmacopoeia of India, p. 40)*" in body
    assert "**Rasāyana** (rejuvenative). 【1】" in body
    assert "- 【1】 Ayurvedic Pharmacopoeia of India, p. 40" in body
    assert _uncited_prose(body) == []


def test_fully_cited_answer_is_left_alone():
    answer = "Amavata is treated with Guggulu【1】 and diet changes【2】."
    out = enforce_cited_body(answer)
    assert out["answer"] == answer
    assert out["general_guidance"] == out["moved_to_guidance"] == out["removed_uncited"] == []


def test_models_own_section_is_kept_and_labeled():
    out = enforce_cited_body(RESPONSE_COMPLIANT)
    assert out["general_guidance"] == ["Avoid during pregnancy unless a practitioner advises otherwise."]
    assert out["moved_to_guidance"] == out["removed_uncited"] == []
    assert out["answer"].count(GENERAL_GUIDANCE_HEADING) == 1
    assert out["answer"].index("Sources Used") < out["answer"].index(GENERAL_GUIDANCE_HEADING)


@pytest.mark.parametrize("heading", [
    "## General guidance (not from the cited sources)",
    "**General guidance (not from the cited sources)**",
    "General guidance (not from the cited sources):",
    "### General Guidance:",
])
def test_section_heading_variants_are_recognised(heading):
    answer = f"Ashwagandha is Balya 【1】.\n\n{heading}\n- Avoid during pregnancy."
    out = enforce_cited_body(answer)
    assert out["general_guidance"] == ["Avoid during pregnancy."]
    assert out["answer"] == (f"Ashwagandha is Balya 【1】.\n\n{GENERAL_GUIDANCE_HEADING}\n"
                             "- Avoid during pregnancy.")


def test_section_ends_at_next_heading():
    answer = ("Claim 【1】.\n\n**General guidance (not from the cited sources):**\n"
              "- Avoid in pregnancy.\n\n**Sources Used:**\n- 【1】 doc, p. 2")
    out = enforce_cited_body(answer)
    assert out["general_guidance"] == ["Avoid in pregnancy."]
    assert out["answer"].startswith("Claim 【1】.\n\n**Sources Used:**\n- 【1】 doc, p. 2")


def test_sentence_whose_only_marker_was_hallucinated_counts_as_uncited():
    raw = "Guggulu helps with joint pain【1】. It also cures every disease【5】."
    verified = verify_citations(raw, _sources(1))
    out = enforce_cited_body(verified["answer"])
    assert verified["hallucinated_citations"] == [5]
    assert out["removed_uncited"] == ["It also cures every disease."]
    assert out["answer"] == "Guggulu helps with joint pain【1】."


def test_uncited_sentence_inside_a_cited_list_item():
    answer = "- Ashwagandha is Rasāyana 【1】. Consult a doctor before use."
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == ["Consult a doctor before use."]
    assert out["answer"].startswith("- Ashwagandha is Rasāyana 【1】.\n\n" + GENERAL_GUIDANCE_HEADING)


def test_statement_that_sources_lack_something_stays():
    answer = ("Ashwagandha is Balya 【1】. The provided sources do not state a dose. "
              "I cannot confirm its Vipāka from these passages.")
    out = enforce_cited_body(answer)
    assert out["answer"] == answer
    assert out["removed_uncited"] == []


def test_answer_that_only_says_sources_are_insufficient_stays():
    answer = ("The provided source passages do not contain information about Ashwagandha. "
              "I am unable to provide these properties.")
    assert enforce_cited_body(answer)["answer"] == answer


def test_claim_about_texts_in_general_is_not_exempt():
    # "Classical texts do not ..." is a claim about the literature, not a note
    # about the retrieved passages: it needs a citation like any other.
    answer = "Ashwagandha is Balya 【1】. Classical texts do not recommend it in pregnancy."
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == ["Classical texts do not recommend it in pregnancy."]


def test_abbreviations_do_not_split_sentences():
    answer = ("Dose is 3 to 6 g, e.g. as Churna with milk 【2】. "
              "See Ch. 3 and p. 40 of the monograph 【1】.")
    out = enforce_cited_body(answer)
    assert out["answer"] == answer


def test_marker_after_the_full_stop_belongs_to_that_sentence():
    answer = "It is Balya (strengthens). 【1】 It is also Rasāyana. 【1】"
    assert enforce_cited_body(answer)["answer"] == answer


def test_uncited_table_is_taken_out():
    answer = ("Ashwagandha is Balya 【1】.\n\n"
              "| Herb | Toxicity |\n|---|---|\n| Ashwagandha | low |")
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == ["| Herb | Toxicity |\n|---|---|\n| Ashwagandha | low |"]
    assert out["answer"].startswith("Ashwagandha is Balya 【1】.\n\n" + GENERAL_GUIDANCE_HEADING)
    assert "\n\n| Herb | Toxicity |" in out["answer"]


def test_lead_in_and_its_uncited_list_move_together_in_order():
    answer = ("Ashwagandha is Balya 【1】.\n\n"
              "It is contraindicated in the following:\n"
              "- Pregnancy\n"
              "- Hyperthyroidism")
    out = enforce_cited_body(answer)
    # "Hyperthyroidism" has no safety keyword of its own but goes with its list.
    assert out["moved_to_guidance"] == [
        "It is contraindicated in the following:", "Pregnancy", "Hyperthyroidism"]
    assert out["removed_uncited"] == []
    assert _body(out["answer"]) == "Ashwagandha is Balya 【1】."


def test_run_of_uncited_items_is_moved_or_removed_as_one():
    answer = "**Precautions**\n- Avoid during pregnancy.\n- Hyperthyroidism.\n\nIt is Balya 【1】."
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == ["Avoid during pregnancy.", "Hyperthyroidism."]
    assert out["removed_uncited"] == []


def test_lead_in_stays_when_its_list_is_cited():
    answer = "Its actions are:\n- Balya 【1】\n- Rasāyana 【1】"
    assert enforce_cited_body(answer)["answer"] == answer


def test_lead_in_stays_when_part_of_its_list_is_cited():
    answer = "Its actions are:\n- Vṛṣya\n- Balya 【1】"
    out = enforce_cited_body(answer)
    assert out["answer"] == "Its actions are:\n- Balya 【1】"
    assert out["removed_uncited"] == ["Vṛṣya"]


def test_heading_left_empty_is_dropped():
    answer = ("## Properties\nAshwagandha is Balya 【1】.\n\n"
              "## Safety\n- Avoid during pregnancy.\n- Caution with sedatives.")
    out = enforce_cited_body(answer)
    assert "## Safety" not in out["answer"]
    assert out["answer"].startswith("## Properties\nAshwagandha is Balya 【1】.\n\n" + GENERAL_GUIDANCE_HEADING)
    assert out["moved_to_guidance"] == ["Avoid during pregnancy.", "Caution with sedatives."]


def test_numbered_formulation_headings_keep_their_cited_items():
    answer = ("1. **Ashwagandha Churna**\n   - Dose: 3 to 6 g 【2】\n"
              "2. **Ashwagandharishta**\n   - Dose: 12 to 24 ml 【3】")
    assert enforce_cited_body(answer)["answer"] == answer


def test_disclaimer_with_line_breaks_is_kept_once_at_the_end():
    out = enforce_cited_body(RESPONSE_INLINE_CAUTION)
    assert out["answer"].endswith(_PRACTITIONER_DISCLAIMER)
    assert out["answer"].count("qualified practitioner (Vaidya) guidance") == 1
    assert out["removed_uncited"] == ["It is one of the best-known adaptogens in the world."]


def test_italic_disclaimer_is_recognised():
    answer = f"Claim 【1】.\n\n*{_PRACTITIONER_DISCLAIMER}*"
    assert enforce_cited_body(answer)["answer"] == f"Claim 【1】.\n\n{_PRACTITIONER_DISCLAIMER}"


def test_no_disclaimer_is_added_when_the_model_left_it_out():
    # Adding it is safety.apply_safety_checks's job, not this step's.
    assert _PRACTITIONER_DISCLAIMER not in enforce_cited_body("Claim 【1】.")["answer"]


@pytest.mark.parametrize("response", [RESPONSE_INLINE_CAUTION, RESPONSE_COMPLIANT])
def test_running_twice_changes_nothing(response):
    once = enforce_cited_body(response)
    twice = enforce_cited_body(once["answer"])
    assert twice["answer"] == once["answer"]
    assert twice["moved_to_guidance"] == twice["removed_uncited"] == []


# ── the prompt and the parser agree ──────────────────────────────────

def test_prompt_names_the_heading_the_parser_recognises():
    assert GENERAL_GUIDANCE_HEADING in AYURKOSHA_SYSTEM_PROMPT


def test_prompt_no_longer_asks_for_uncited_safety_text_in_the_body():
    assert "Include them." not in AYURKOSHA_SYSTEM_PROMPT
    assert "do not put it in the answer body" in AYURKOSHA_SYSTEM_PROMPT


# ── generation with a mocked LLM response ────────────────────────────

class _FakeMessages:
    def __init__(self, text):
        self.text = text
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.text)])


@pytest.fixture
def fake_llm(monkeypatch):
    """Point generator's API client at a fake that returns a set response."""
    def install(text):
        messages = _FakeMessages(text)
        monkeypatch.setattr(generator, "_client", SimpleNamespace(messages=messages))
        return messages
    return install


@pytest.fixture
def no_safety_lookup(monkeypatch):
    """safety.py's per-herb contraindication lookup returns nothing (no Cohere/Pinecone)."""
    from src.retrieval import semantic
    monkeypatch.setattr(semantic, "semantic_search", lambda *a, **k: [])


def test_generation_sends_the_new_prompt(fake_llm):
    messages = fake_llm(RESPONSE_COMPLIANT)
    generator.generate_answer("What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha?", "【Source 1】 ...")
    assert messages.calls[0]["system"] == AYURKOSHA_SYSTEM_PROMPT


@pytest.mark.parametrize("response", [RESPONSE_INLINE_CAUTION, RESPONSE_COMPLIANT])
def test_mocked_generation_to_final_answer(fake_llm, no_safety_lookup, response):
    fake_llm(response)
    raw = generator.generate_answer("What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha?", "ctx")
    verified = verify_citations(raw, _sources(1))
    grounded = enforce_cited_body(verified["answer"])
    final = apply_safety_checks(grounded["answer"], _sources(1))

    assert _uncited_prose(_body(final)) == []
    assert final.count(GENERAL_GUIDANCE_HEADING) == 1
    assert final.count(_PRACTITIONER_DISCLAIMER) == 1
    guidance = final.split(GENERAL_GUIDANCE_HEADING)[1]
    assert "pregnancy" in guidance and "【" not in guidance


def test_query_pipeline_reports_what_was_taken_out(fake_llm, no_safety_lookup, monkeypatch):
    from api.routes import query as q
    from api.schemas import QueryRequest

    chunk = {"chunk_id": "c1", "text": "Aśvagandhā ... Rasa: Tikta, Kaṣāya ...",
             "metadata": {"citation": "Ayurvedic Pharmacopoeia of India", "page": 40}}
    monkeypatch.setattr(q, "infer_doc_type_filter", lambda question: None)
    monkeypatch.setattr(q, "expand_query", lambda question: [question])
    monkeypatch.setattr(q, "semantic_search", lambda *a, **k: [chunk])
    monkeypatch.setattr(q, "keyword_search", lambda *a, **k: [])
    monkeypatch.setattr(q, "rerank", lambda question, results, **k: results)
    monkeypatch.setattr(q, "mmr_rerank", lambda question, results, **k: results)
    monkeypatch.setattr(q, "expand_to_parents", lambda chunks, store: chunks)
    fake_llm(RESPONSE_INLINE_CAUTION)

    resp = q.run_query_pipeline(
        QueryRequest(question="What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha?"), None)

    assert resp.moved_to_guidance == [
        "It should be avoided during pregnancy and used with caution alongside thyroid medication."]
    assert resp.removed_uncited == ["It is one of the best-known adaptogens in the world."]
    assert [s.citation_number for s in resp.sources] == [1]
    assert _uncited_prose(_body(resp.answer)) == []


def test_query_pipeline_lists_a_source_cited_by_match(fake_llm, no_safety_lookup, monkeypatch):
    from api.routes import query as q
    from api.schemas import QueryRequest

    chunks = [{"chunk_id": "c1", "text": "Aśvagandhā ... Karma: Balya, Rasāyana.",
               "metadata": {"citation": "Ayurvedic Pharmacopoeia of India", "page": 40}},
              {"chunk_id": "c2", "text": "Aśvagandhā is contraindicated in pregnancy and hyperthyroidism.",
               "metadata": {"citation": "Ayurvedic Pharmacopoeia of India", "page": 41}}]
    monkeypatch.setattr(q, "infer_doc_type_filter", lambda question: None)
    monkeypatch.setattr(q, "expand_query", lambda question: [question])
    monkeypatch.setattr(q, "semantic_search", lambda *a, **k: chunks)
    monkeypatch.setattr(q, "keyword_search", lambda *a, **k: [])
    monkeypatch.setattr(q, "rerank", lambda question, results, **k: results)
    monkeypatch.setattr(q, "mmr_rerank", lambda question, results, **k: results)
    monkeypatch.setattr(q, "expand_to_parents", lambda chunks, store: chunks)
    monkeypatch.setattr(q, "reorder_chunks", lambda chunks: chunks)
    fake_llm("Ashwagandha is Balya 【1】. It is contraindicated in pregnancy and hyperthyroidism.")

    resp = q.run_query_pipeline(QueryRequest(question="Is Ashwagandha safe in pregnancy?"), None)

    assert resp.cited_by_match == ["It is contraindicated in pregnancy and hyperthyroidism. 【2】"]
    assert [s.citation_number for s in resp.sources] == [1, 2]
    assert resp.moved_to_guidance == resp.removed_uncited == []


def _lines_without_a_source(final):
    """Prose lines of a final answer that show no source.

    Body lines need a 【N】; lines under the General guidance heading are
    labeled by it; Safety Notes lines end with "(document, p. N)" or the
    standard-warning label; the disclaimer is AyurKosha's closing statement.
    """
    out, section = [], "body"
    for line in final.splitlines():
        s = line.strip()
        if s == GENERAL_GUIDANCE_HEADING:
            section = "guidance"
            continue
        if s == "Safety Notes:":
            section = "safety"
            continue
        if not s or s.startswith("|") or s == _PRACTITIONER_DISCLAIMER or re.fullmatch(r"\*\*[^*]+\*\*:?", s):
            continue
        if section == "body" and not re.search(r"【\d+】", s):
            out.append(s)
        elif section == "safety" and not re.search(r"\((?:[^()]+, p\. \d+|standard AyurKosha warning[^()]*)\)$", s):
            out.append(s)
    return out


@pytest.mark.parametrize("response", [RESPONSE_INLINE_CAUTION, RESPONSE_COMPLIANT])
def test_every_line_of_the_final_answer_shows_its_source(fake_llm, monkeypatch, response):
    from src.retrieval import semantic

    monkeypatch.setattr(semantic, "semantic_search", lambda *a, **k: [{
        "text": "Aśvagandhā is contraindicated in pregnancy.",
        "metadata": {"citation": "Ayurvedic Pharmacopoeia of India", "page": 41.0}}])
    fake_llm(response)
    raw = generator.generate_answer("What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha?", "ctx")
    final = apply_safety_checks(enforce_cited_body(verify_citations(raw, _sources(1))["answer"])["answer"],
                                _sources(1))

    assert "(Ayurvedic Pharmacopoeia of India, p. 41)" in final
    assert _lines_without_a_source(final) == []


# ── the answer from the 2026-12-12 demo run ──────────────────────────
# The model's raw answer to the Ashwagandha question with the new prompt (two
# dashes rewritten). Every sentence is cited, so nothing should change except
# the disclaimer moving to the end.

RESPONSE_DEMO_RUN = """# Properties of Ashwagandha (*Withania somnifera*)

## Pharmacological Properties (Rasa, Guṇa, Vīrya, Vipāka)

According to the Ayurvedic Pharmacopoeia of India, Ashwagandha (*Withania somnifera*) has the following properties: 【1】

| Property | Value |
|---|---|
| **Rasa** (taste) | Tikta (bitter), Kaṣāya (astringent) |
| **Guṇa** (quality) | Laghu (light) |
| **Vīrya** (potency) | Uṣṇa (hot) |
| **Vipāka** (post-digestive taste) | Madhura (sweet) |

【1】

## Karma (Actions)

Ashwagandha is described as **Vātakaphāpaha** (pacifies Vāta and Kapha doṣas), **Balya** (strength-promoting), **Rasāyana** (rejuvenating/adaptogenic), and **Vājīkaraṇa** (aphrodisiac). 【1】

## Constituents

The herb contains **alkaloids and withanolides** as its primary active constituents. 【1】

## Therapeutic Uses

Its principal therapeutic applications include **Kṣaya** (wasting/emaciation), **Daurbalya** (debility/weakness), **Vātaroga** (disorders of Vāta), **Śotha** (inflammation/oedema), and **Klaibya** (sexual dysfunction). 【1】

## Dose

The recommended dose is **3 to 6 g of the drug in powder form**. 【1】

## Important Formulations

Key classical formulations include **Aśvagandhādyariṣṭa**, **Aśvagandhādi Lehya**, and **Balāśvagandhalākṣādi Taila**. 【1】

---

**Sources Used:**
- 【1】 Ayurvedic Pharmacopoeia of India, p. 40, Properties and Action section

---

*This information is for educational and clinical reference purposes. Ayurvedic treatments should be administered under qualified practitioner (Vaidya) guidance.*"""


def test_demo_run_answer_keeps_its_structure():
    out = enforce_cited_body(RESPONSE_DEMO_RUN)
    head = RESPONSE_DEMO_RUN.split("\n\n---\n\n*This information")[0]
    assert out["answer"] == head + "\n\n" + _PRACTITIONER_DISCLAIMER
    assert out["answer"].startswith("# Properties of Ashwagandha (*Withania somnifera*)\n\n## Pharmacological")
    assert out["moved_to_guidance"] == out["removed_uncited"] == []


def test_demo_run_answer_with_uncited_text_still_reads_cleanly():
    answer = RESPONSE_DEMO_RUN.replace(
        "and **Vājīkaraṇa** (aphrodisiac). 【1】",
        "and **Vājīkaraṇa** (aphrodisiac). 【1】 However, it should be avoided during pregnancy.",
    ).replace(
        "The herb contains **alkaloids and withanolides** as its primary active constituents. 【1】",
        "It is often called Indian ginseng.",
    )
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == ["It should be avoided during pregnancy."]
    assert out["removed_uncited"] == ["It is often called Indian ginseng."]
    body = _body(out["answer"])
    assert "## Constituents" not in body                              # its only sentence went
    assert "\n\n## Karma (Actions)\n\nAshwagandha is described as" in body
    assert "(aphrodisiac). 【1】\n\n## Therapeutic Uses" in body       # no stray space or blank section
    assert out["answer"].endswith(
        f"{GENERAL_GUIDANCE_HEADING}\n- It should be avoided during pregnancy.\n\n{_PRACTITIONER_DISCLAIMER}")


def test_title_followed_by_subheadings_is_kept():
    answer = "# Ashwagandha\n\n## Rasa\n\nTikta 【1】.\n\n## Safety\n\nAvoid in pregnancy."
    out = enforce_cited_body(answer)
    assert _body(out["answer"]) == "# Ashwagandha\n\n## Rasa\n\nTikta 【1】."


def test_linking_word_is_dropped_when_its_sentence_went():
    answer = "Ashwagandha is widely sold online. However, its Vīrya is Uṣṇa 【1】."
    out = enforce_cited_body(answer)
    assert out["answer"] == "Its Vīrya is Uṣṇa 【1】."
    assert out["removed_uncited"] == ["Ashwagandha is widely sold online."]


def test_linking_word_stays_when_the_sentence_before_it_stays():
    answer = "Its Rasa is Tikta 【1】. However, its Vipāka is Madhura 【1】."
    assert enforce_cited_body(answer)["answer"] == answer


# ── the Brahmi answer from the 2026-12-13 demo run ───────────────────
# "What are the properties of Brahmi?" The raw answer wasn't saved; this is
# rebuilt from the cited pages and what was moved and removed: the Karma list
# under a cited lead-in (moved to General guidance), the Therapeutic Uses list
# above a trailing citation line (removed), and the botanical name, split at
# its abbreviations and partly removed. The two sources are the passages the
# model saw (Ayurvedic Pharmacopoeia of India, Brahmi monograph).

BRAHMI_SOURCE_3 = r"""11. Brahmi (W.P.)
BRĀHMĪ (Whole Plant)
{\rtf1\ansi\deff0{\fonttbl{\f0\fnil\fcharset0 AS1-TTBidisha;}}
\viewkind4\uc1\pard\lang1033\f0\fs41 Br\'a1hm\'a2 consists of dried whole plant of \i Bacopa
monnieri \i0 (Linn.) Wettst., Syn. \i Herpestis monnieria \i0 (Linn.) H.B.& K. (Fam.
Scrophulariaceae); a glabrous, succulent, small, prostrate or creeping annual herb, found
throughout India in wet and damp places.
\par }
SYNONYMS
Sanskrit : Sarasvatī, Kapotavaṅka"""

BRAHMI_SOURCE_4 = """CONSTITUENTS - Alkaloids

PROPERTIES AND ACTION
Rasa : Tikta, Kaṣāya, Madhura
Guṇa : Laghu, Sara
Vīrya : Śīta
Vipāka : Madhura
Karma : Vātahara, Kaphahara, Rasāyana, Āyuṣya, Medhya, Matiprada, Svarya,
Prajāsthāpana, Viṣahara, Mohahara
IMPORTANT FORMULATIONS - Sārasvatāriṣṭa, Brāhmī Ghṛta, Ratnagiri Rasa, Brāhmī
Vaṭī, Sārasvata Cūrṇa, Smṛtisāgara Rasa
THERAPEUTIC USES - Kuṣṭha, Jvara, Śopha, Pāṇḍu, Prameha, Mānasavikāra
DOSE - 1-3 g in powder form."""

BRAHMI_SOURCES = ["Ayurvedic Formulary of India, unrelated page.",
                  "Ashtanga Hridaya, unrelated page.", BRAHMI_SOURCE_3, BRAHMI_SOURCE_4]

BRAHMI_BOTANICAL = (
    "According to the Ayurvedic Pharmacopoeia of India, Brāhmī consists of the dried whole plant of "
    "*Bacopa monnieri* (Linn.) Wettst., syn. *Herpestis monnieria* (Linn.) H.B. & K. "
    "(Fam. Scrophulariaceae), a glabrous, succulent, small, prostrate or creeping annual herb "
    "found throughout India in wet and damp places. 【3】")

BRAHMI_KARMA = """According to the Pharmacopoeia, Brāhmī has the following therapeutic actions 【4】:

- **Vātahara**: pacifies Vāta doṣa
- **Kaphahara**: pacifies Kapha doṣa
- **Rasāyana**: rejuvenative
- **Āyuṣya**: promotes longevity
- **Medhya**: enhances intellect and memory
- **Matiprada**: improves cognition
- **Svarya**: improves the voice
- **Prajāsthāpana**: supports conception and a healthy pregnancy
- **Viṣahara**: anti-toxic, counteracts poisons
- **Mohahara**: relieves delusion and confusion"""

BRAHMI_USES = """Brāhmī is indicated in:

- **Kuṣṭha** (skin diseases)
- **Jvara** (fever)
- **Śopha** (oedema)
- **Pāṇḍu** (anaemia)
- **Prameha** (urinary disorders including diabetes)
- **Mānasavikāra** (mental disorders)

【4】"""

BRAHMI_GUIDANCE_ITEM = ("Brāhmī may add to the effect of sedative medicines; "
                        "consult a practitioner before combining them.")

RESPONSE_BRAHMI = f"""# Properties of Brahmi (*Bacopa monnieri*)

## Botanical Identity

{BRAHMI_BOTANICAL}

## Pharmacological Properties (Rasa, Guṇa, Vīrya, Vipāka)

Brāhmī has the following properties: 【4】

| Property | Value |
|---|---|
| **Rasa** (taste) | Tikta (bitter), Kaṣāya (astringent), Madhura (sweet) |
| **Guṇa** (quality) | Laghu (light), Sara (mobile) |
| **Vīrya** (potency) | Śīta (cold) |
| **Vipāka** (post-digestive taste) | Madhura (sweet) |

【4】

## Karma (Therapeutic Actions)

{BRAHMI_KARMA}

## Therapeutic Uses

{BRAHMI_USES}

## Dose

The recommended dose is **1 to 3 g** of the drug in powder form. 【4】

## Important Formulations

Key formulations include **Sārasvatāriṣṭa**, **Brāhmī Ghṛta**, **Ratnagiri Rasa**, **Brāhmī Vaṭī**, **Sārasvata Cūrṇa** and **Smṛtisāgara Rasa**. 【4】

---

**Sources Used:**
- 【3】 Ayurvedic Pharmacopoeia of India, p. 276
- 【4】 Ayurvedic Pharmacopoeia of India, p. 278

**General guidance (not from the cited sources):**
- {BRAHMI_GUIDANCE_ITEM}

---

*{_PRACTITIONER_DISCLAIMER}*"""


def _guidance_section(answer):
    return answer.split(GENERAL_GUIDANCE_HEADING)[1] if GENERAL_GUIDANCE_HEADING in answer else ""


def test_brahmi_answer_keeps_everything_the_cited_pages_support():
    out = enforce_cited_body(RESPONSE_BRAHMI, BRAHMI_SOURCES)
    assert out["moved_to_guidance"] == out["removed_uncited"] == []
    assert out["general_guidance"] == [BRAHMI_GUIDANCE_ITEM]
    body = _body(out["answer"])
    assert f"\n\n{BRAHMI_BOTANICAL}\n\n" in body          # bug 2: the botanical name is whole
    assert f"\n\n{BRAHMI_KARMA}\n\n" in body              # bug 1: the list under its cited lead-in
    assert f"\n\n{BRAHMI_USES}\n\n" in body               # bug 1: the list above its citation line
    head = RESPONSE_BRAHMI.split("\n\n---\n\n**Sources Used:**")[0]
    assert body.startswith(head)


def test_brahmi_general_guidance_holds_nothing_from_the_cited_pages():
    out = enforce_cited_body(RESPONSE_BRAHMI, BRAHMI_SOURCES)
    section = _guidance_section(out["answer"])
    for term in ("Vātahara", "Medhya", "Prajāsthāpana", "Viṣahara", "Kuṣṭha", "Mānasavikāra",
                 "Herpestis", "Scrophulariaceae"):
        assert term not in section
    assert section.strip().startswith(f"- {BRAHMI_GUIDANCE_ITEM}")


def test_brahmi_answer_through_safety_checks(no_safety_lookup):
    verified = verify_citations(RESPONSE_BRAHMI, _sources(4))
    final = apply_safety_checks(enforce_cited_body(verified["answer"], BRAHMI_SOURCES)["answer"], _sources(4))
    assert BRAHMI_KARMA in final and BRAHMI_USES in final and BRAHMI_BOTANICAL in final
    assert final.count(GENERAL_GUIDANCE_HEADING) == 1
    assert final.count(_PRACTITIONER_DISCLAIMER) == 1


def test_brahmi_answer_without_source_texts_is_the_same():
    with_texts = enforce_cited_body(RESPONSE_BRAHMI, BRAHMI_SOURCES)
    assert enforce_cited_body(RESPONSE_BRAHMI) == with_texts


def test_brahmi_answer_running_twice_changes_nothing():
    once = enforce_cited_body(RESPONSE_BRAHMI, BRAHMI_SOURCES)
    twice = enforce_cited_body(once["answer"], BRAHMI_SOURCES)
    assert twice["answer"] == once["answer"]


# ── 1. list items and tables take the citation of a lead-in or citation line

@pytest.mark.parametrize("answer", [
    "Its actions 【4】:\n- **Vātahara**: pacifies Vāta\n- **Medhya**: enhances intellect",
    "Its actions: 【4】\n- **Vātahara**: pacifies Vāta\n- **Medhya**: enhances intellect",
    "Its actions:\n\n- **Vātahara**: pacifies Vāta\n- **Medhya**: enhances intellect\n\n【4】",
    "- **Vātahara**: pacifies Vāta\n- **Medhya**: enhances intellect\n【4】 *(Pharmacopoeia, p. 278)*",
    "Its properties: 【4】\n\n| Rasa | Tikta |\n|---|---|\n| Vīrya | Śīta |",
])
def test_list_or_table_takes_the_citation_of_its_lead_in_or_citation_line(answer):
    out = enforce_cited_body(answer)
    assert out["answer"] == answer
    assert out["moved_to_guidance"] == out["removed_uncited"] == []


def test_cited_list_item_covers_only_its_own_sub_items():
    answer = ("- **Karma** 【4】:\n  - Vātahara\n  - Medhya\n"
              "- Its other uses:\n  - Fast weight loss")
    out = enforce_cited_body(answer)
    assert out["answer"] == "- **Karma** 【4】:\n  - Vātahara\n  - Medhya"
    assert out["removed_uncited"] == ["Its other uses:", "Fast weight loss"]


def test_uncited_lead_in_still_gives_no_citation():
    answer = "Brāhmī is Medhya 【4】.\n\nIts other uses:\n- Fast weight loss\n- Hair growth"
    out = enforce_cited_body(answer)
    assert out["answer"] == "Brāhmī is Medhya 【4】."
    assert out["removed_uncited"] == ["Its other uses:", "Fast weight loss", "Hair growth"]


# ── 2. sentences split safely around abbreviations ───────────────────

@pytest.mark.parametrize("sentence", [
    BRAHMI_BOTANICAL,
    "Guḍūcī is *Tinospora cordifolia* (Willd.) Miers ex Hook. f. & Thoms. (Fam. Menispermaceae). 【2】",
    "Maṇḍūkaparṇī is *Centella asiatica* (Linn.) Urban, Syn. *Hydrocotyle asiatica* Linn. (Fam. Apiaceae). 【5】",
    "It grows in wet places (see Fig. 3. Habit). 【1】",
])
def test_botanical_names_and_abbreviations_stay_one_sentence(sentence):
    out = enforce_cited_body(sentence)
    assert out["answer"] == sentence
    assert out["removed_uncited"] == []


def test_uncited_sentence_after_a_cited_one_is_still_found():
    answer = "Brāhmī (*Bacopa monnieri* (Linn.) Wettst.) is Medhya 【4】. It cures every illness."
    out = enforce_cited_body(answer)
    assert out["answer"] == "Brāhmī (*Bacopa monnieri* (Linn.) Wettst.) is Medhya 【4】."
    assert out["removed_uncited"] == ["It cures every illness."]


# ── 3. property and action lists are not safety cautions ─────────────

UNCITED_KARMA_LIST = ("- **Prajāsthāpana**: supports conception and a healthy pregnancy\n"
                      "- **Viṣahara**: anti-toxic, counteracts poisons\n"
                      "- **Medhya** (detoxifies the mind, lowers the risk of forgetfulness)")


def test_uncited_action_list_is_removed_not_moved():
    out = enforce_cited_body("Brāhmī is Medhya 【4】.\n\n" + UNCITED_KARMA_LIST)
    assert out["moved_to_guidance"] == []
    assert len(out["removed_uncited"]) == 3
    assert GENERAL_GUIDANCE_HEADING not in out["answer"]


def test_uncited_action_list_in_prose_is_removed_not_moved():
    answer = ("Brāhmī is Medhya 【4】. It is also **Prajāsthāpana** (supports pregnancy) "
              "and **Viṣahara** (anti-toxic).")
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == []
    assert out["removed_uncited"] == [
        "It is also **Prajāsthāpana** (supports pregnancy) and **Viṣahara** (anti-toxic)."]


@pytest.mark.parametrize("item", [
    "- **Pregnancy:** avoid use",
    "- Pregnancy and lactation: not recommended",
    "- High doses may be toxic",
    "- Caution with sedatives",
])
def test_caution_in_a_list_still_moves(item):
    out = enforce_cited_body(f"Brāhmī is Medhya 【4】.\n\n{item}")
    assert out["moved_to_guidance"] == [item[2:]]


def test_list_under_a_safety_heading_moves():
    answer = "Brāhmī is Medhya 【4】.\n\n## Precautions\n- Pregnant women\n- Children under five"
    out = enforce_cited_body(answer)
    assert out["moved_to_guidance"] == ["Pregnant women", "Children under five"]


@pytest.mark.parametrize("sentence", [
    "It may interact with thyroid medication.",
    "Pregnant women should use it only under supervision.",
    "Its use in pregnancy has not been studied.",
])
def test_cautions_in_prose_still_move(sentence):
    out = enforce_cited_body(f"Brāhmī is Medhya 【4】. {sentence}")
    assert out["moved_to_guidance"] == [sentence]


# ── uncited text that closely matches a passage takes its citation ──

KARMA_ITEMS = ["**Vātahara**: pacifies Vāta doṣa", "**Kaphahara**: pacifies Kapha doṣa",
               "**Rasāyana**: rejuvenative", "**Medhya**: enhances intellect and memory",
               "**Svarya**: improves the voice", "**Prajāsthāpana**: supports a healthy pregnancy",
               "**Viṣahara**: anti-toxic, counteracts poisons", "**Mohahara**: relieves delusion"]


def test_uncited_caution_the_cited_page_states_takes_its_citation():
    sources = ["Aśvagandhā ... Karma: Balya. It is contraindicated in pregnancy and hyperthyroidism."]
    answer = "Ashwagandha is Balya 【1】. It is contraindicated in pregnancy and hyperthyroidism."
    out = enforce_cited_body(answer, sources)
    assert out["answer"] == answer + " 【1】"
    assert out["cited_by_match"] == ["It is contraindicated in pregnancy and hyperthyroidism. 【1】"]
    assert out["moved_to_guidance"] == out["removed_uncited"] == []


def test_caution_matching_a_passage_the_model_saw_but_did_not_cite_takes_its_number():
    sources = ["Aśvagandhā ... Karma: Balya.",
               "It is contraindicated in pregnancy and hyperthyroidism."]
    answer = "Ashwagandha is Balya 【1】. It is contraindicated in pregnancy and hyperthyroidism."
    out = enforce_cited_body(answer, sources)
    assert out["cited_by_match"] == ["It is contraindicated in pregnancy and hyperthyroidism. 【2】"]
    assert out["moved_to_guidance"] == []


def test_cited_passage_is_preferred_to_an_uncited_one():
    sources = ["It is contraindicated in pregnancy and hyperthyroidism.",
               "Aśvagandhā ... Karma: Balya. It is contraindicated in pregnancy and hyperthyroidism."]
    answer = "Ashwagandha is Balya 【2】. It is contraindicated in pregnancy and hyperthyroidism."
    out = enforce_cited_body(answer, sources)
    assert out["cited_by_match"] == ["It is contraindicated in pregnancy and hyperthyroidism. 【2】"]


@pytest.mark.parametrize("source, sentence", [
    ("It is contraindicated in pregnancy.", "It is not contraindicated in pregnancy."),
    ("It is not contraindicated in pregnancy.", "It is contraindicated in pregnancy."),
    ("Use with sedatives is not advised.", "It is safe to use with sedatives."),
])
def test_opposite_negation_takes_no_citation(source, sentence):
    out = enforce_cited_body(f"Aśvagandhā is Balya 【1】. {sentence}", [f"Aśvagandhā. {source}"])
    assert out["cited_by_match"] == []
    assert out["answer"].startswith("Aśvagandhā is Balya 【1】.")
    assert sentence in out["moved_to_guidance"] + out["removed_uncited"]


def test_another_herbs_page_gives_no_citation():
    sources = ["Aśvagandhā ... Karma: Balya.",
               "Śatāvarī ... Śatāvarī is contraindicated in pregnancy and hyperthyroidism."]
    for sentence in ("Ashwagandha is contraindicated in pregnancy and hyperthyroidism.",
                     "It is contraindicated in pregnancy and hyperthyroidism."):
        out = enforce_cited_body(f"Ashwagandha is Balya 【1】. {sentence}", sources)
        assert out["cited_by_match"] == []
        assert out["moved_to_guidance"] == [sentence]


def test_loose_word_overlap_gives_no_citation():
    # Two of the five content words is not a close match.
    sources = ["Aśvagandhā. It is used in pregnancy as a tonic."]
    sentence = "It may raise thyroid hormone levels in pregnancy."
    out = enforce_cited_body(f"Aśvagandhā is Balya 【1】. {sentence}", sources)
    assert out["cited_by_match"] == []
    assert out["moved_to_guidance"] == [sentence]


def test_uncited_list_of_terms_the_page_lists_on_a_wrapped_line_takes_its_citation():
    # The Karma line on the page is wrapped over two lines.
    answer = ("Brāhmī is Medhya 【4】.\n\nBrāhmī has the following actions:\n\n"
              + "\n".join(f"- {i}" for i in KARMA_ITEMS) + "\n- **Hṛdya**: good for the heart")
    out = enforce_cited_body(answer, BRAHMI_SOURCES)
    assert out["cited_by_match"] == [f"{i} 【4】" for i in KARMA_ITEMS]
    assert out["removed_uncited"] == ["**Hṛdya**: good for the heart"]
    assert "Brāhmī has the following actions:\n\n- **Vātahara**: pacifies Vāta doṣa 【4】" in out["answer"]
    assert out["moved_to_guidance"] == []


def test_term_list_under_a_safety_heading_takes_its_citation_not_the_guidance_label():
    # Under a safety heading it would move, but the cited page lists these terms.
    items = KARMA_ITEMS[:4]
    answer = "Brāhmī is Medhya 【4】.\n\n## Safety\n" + "\n".join(f"- {i}" for i in items)
    out = enforce_cited_body(answer, BRAHMI_SOURCES)
    assert out["moved_to_guidance"] == out["removed_uncited"] == []
    assert out["cited_by_match"] == [f"{i} 【4】" for i in items]
    assert enforce_cited_body(answer)["moved_to_guidance"] == items  # without the page text it would move


def test_two_terms_are_not_enough_for_a_term_list_match():
    answer = "Brāhmī is Medhya 【4】.\n\n- **Vātahara**: pacifies Vāta\n- **Mohahara**: relieves delusion"
    out = enforce_cited_body(answer, BRAHMI_SOURCES)
    assert out["cited_by_match"] == []
    assert len(out["removed_uncited"]) == 2


def test_model_guidance_item_a_passage_states_moves_into_the_body_with_its_citation():
    answer = ("Brāhmī is Medhya 【4】.\n\n---\n\n**Sources Used:**\n- 【4】 Ayurvedic Pharmacopoeia of India, p. 278"
              "\n\n" + GENERAL_GUIDANCE_HEADING + "\n"
              "- It is used in Kuṣṭha, Jvara, Śopha, Pāṇḍu, Prameha and Mānasavikāra.\n"
              f"- {BRAHMI_GUIDANCE_ITEM}")
    out = enforce_cited_body(answer, BRAHMI_SOURCES)
    moved_in = "It is used in Kuṣṭha, Jvara, Śopha, Pāṇḍu, Prameha and Mānasavikāra. 【4】"
    assert out["cited_by_match"] == [moved_in]
    assert out["general_guidance"] == [BRAHMI_GUIDANCE_ITEM]
    assert out["removed_uncited"] == []
    assert out["answer"].startswith(
        "Brāhmī is Medhya 【4】.\n\n**Also stated in the sources:**\n"
        f"- {moved_in}\n\n---\n\n**Sources Used:**")


def test_sourced_caution_from_the_models_guidance_goes_under_a_cautions_heading():
    sources = ["Aśvagandhā ... Karma: Balya. It is contraindicated in pregnancy and hyperthyroidism."]
    answer = ("Ashwagandha is Balya 【1】.\n\n" + GENERAL_GUIDANCE_HEADING + "\n"
              "- It is contraindicated in pregnancy and hyperthyroidism.")
    out = enforce_cited_body(answer, sources)
    assert out["answer"] == ("Ashwagandha is Balya 【1】.\n\n**Cautions stated in the sources:**\n"
                             "- It is contraindicated in pregnancy and hyperthyroidism. 【1】")
    assert out["general_guidance"] == []


# A caution whose words are on the cited page, but in lines too far apart to
# be a close match: found in the page under the loose check all the same.
SPREAD_SOURCE = ("Aśvagandhā\nPregnancy : avoid\nRasa : Tikta, Kaṣāya, Madhura\nGuṇa : Laghu, Snigdha\n"
                 "Vīrya : Uṣṇa\nVipāka : Madhura\nKarma : Balya, Rasāyana, Vājīkaraṇa\n"
                 "Sedatives : interaction reported")
SPREAD_CAUTION = "Avoid it in pregnancy and watch for an interaction with sedatives."


@pytest.mark.parametrize("answer", [
    f"Aśvagandhā is Balya 【1】. {SPREAD_CAUTION}",
    f"Aśvagandhā is Balya 【1】.\n\n## Precautions\n- {SPREAD_CAUTION}",
    f"Aśvagandhā is Balya 【1】.\n\n{GENERAL_GUIDANCE_HEADING}\n- {SPREAD_CAUTION}",
])
def test_safety_caution_is_never_dropped(answer):
    out = enforce_cited_body(answer, [SPREAD_SOURCE])
    assert out["removed_uncited"] == [] and out["cited_by_match"] == []
    assert out["general_guidance"] == [SPREAD_CAUTION]


def test_model_guidance_that_repeats_a_cited_page_loosely_is_removed():
    # Not a caution, and its words are on the cited page but spread over
    # lines (Rasa, Vīrya, Therapeutic Uses, Formulations): no close match.
    item = "Tikta and Śīta, it treats Kuṣṭha and Prameha with Sārasvatāriṣṭa."
    answer = "Brāhmī is Medhya 【4】.\n\n" + GENERAL_GUIDANCE_HEADING + f"\n- {item}"
    out = enforce_cited_body(answer, BRAHMI_SOURCES)
    assert out["general_guidance"] == []
    assert out["removed_uncited"] == [item]


@pytest.mark.parametrize("answer, sources", [
    ("Ashwagandha is Balya 【1】. It is contraindicated in pregnancy and hyperthyroidism.",
     ["Aśvagandhā ... Karma: Balya. It is contraindicated in pregnancy and hyperthyroidism."]),
    ("Brāhmī is Medhya 【4】.\n\nIts actions:\n" + "\n".join(f"- {i}" for i in KARMA_ITEMS), BRAHMI_SOURCES),
    ("Brāhmī is Medhya 【4】.\n\n**Sources Used:**\n- 【4】 API, p. 278\n\n" + GENERAL_GUIDANCE_HEADING
     + "\n- It is used in Kuṣṭha, Jvara, Śopha, Pāṇḍu, Prameha and Mānasavikāra.", BRAHMI_SOURCES),
])
def test_cited_by_match_running_twice_changes_nothing(answer, sources):
    once = enforce_cited_body(answer, sources)
    twice = enforce_cited_body(once["answer"], sources)
    assert twice["answer"] == once["answer"]
    assert twice["cited_by_match"] == twice["removed_uncited"] == twice["moved_to_guidance"] == []


def test_table_whose_rows_a_passage_states_takes_its_citation():
    table = ("| Property | Value |\n|---|---|\n| **Rasa** (taste) | Tikta (bitter), Kaṣāya (astringent) |\n"
             "| **Vīrya** (potency) | Śīta (cold) |")
    out = enforce_cited_body(f"Brāhmī is Medhya 【4】.\n\n{table}", BRAHMI_SOURCES)
    assert out["answer"] == f"Brāhmī is Medhya 【4】.\n\n{table}\n\n【4】"
    assert out["cited_by_match"] == [f"{table}\n\n【4】"]


def test_table_with_a_row_no_passage_states_takes_no_citation():
    table = ("| Property | Value |\n|---|---|\n| **Rasa** (taste) | Tikta (bitter), Kaṣāya (astringent) |\n"
             "| **Prabhāva** (special action) | Cures insomnia overnight |")
    out = enforce_cited_body(f"Brāhmī is Medhya 【4】.\n\n{table}", BRAHMI_SOURCES)
    assert out["cited_by_match"] == []
    assert out["removed_uncited"] == [table]


# ── the Brahmi demo run of 2026-12-13, word for word ─────────────────
# tests/fixtures/brahmi_demo_2026-12-13.json holds the model's raw answer to
# "What are the properties of Brahmi?" and the text of the four passages it
# saw, as the pipeline passed them to enforce_cited_body. The answer's en
# dashes are stored as JSON escapes, so json.load gives the exact text.

BRAHMI_DEMO = json.loads(
    (Path(__file__).parent / "fixtures" / "brahmi_demo_2026-12-13.json").read_text(encoding="utf-8"))


def _brahmi_demo_final():
    """The raw answer with its disclaimer moved to the end and the rule above it dropped."""
    raw = BRAHMI_DEMO["raw_answer"]
    end = f"\n\n---\n\n*{_PRACTITIONER_DISCLAIMER}*"
    assert raw.endswith(end)
    return raw[:-len(end)] + "\n\n" + _PRACTITIONER_DISCLAIMER


def test_brahmi_demo_answer_is_kept_whole(no_safety_lookup):
    raw, sources = BRAHMI_DEMO["raw_answer"], BRAHMI_DEMO["sources"]
    verified = verify_citations(raw, sources)
    assert verified["answer"] == raw and verified["hallucinated_citations"] == []
    out = enforce_cited_body(verified["answer"], BRAHMI_DEMO["source_texts"])
    assert out["answer"] == _brahmi_demo_final()
    assert out["general_guidance"] == out["moved_to_guidance"] == []
    assert out["removed_uncited"] == out["cited_by_match"] == []
    assert apply_safety_checks(out["answer"], sources) == out["answer"]
    assert enforce_cited_body(raw) == out  # the passage texts change nothing here
    assert enforce_cited_body(out["answer"], BRAHMI_DEMO["source_texts"])["answer"] == out["answer"]


def _without_markers(text):
    return re.sub(r"\s*【\d+】", "", text)


@pytest.mark.parametrize("cited, uncited, number", [
    ("attributed to Brāhmī 【4】:", "attributed to Brāhmī:", 4),       # the Karma list
    ("following conditions 【4】:", "following conditions:", 4),       # the Therapeutic Uses list
    ("damp places 【1】.", "damp places.", 1),                         # the botanical name, over 7 wrapped lines
    ("Smṛtisāgara Rasa 【4】.", "Smṛtisāgara Rasa.", 4),
    ("powder form** 【4】.", "powder form**.", 4),
    ("| Madhura (sweet) |\n\n【4】", "| Madhura (sweet) |", 4),          # the Rasa, Guṇa, Vīrya, Vipāka table
    ("| Not less than 15% |\n\n【4】", "| Not less than 15% |", 4),     # the quality standards table
])
def test_brahmi_demo_text_without_its_citation_takes_it_back_by_match(cited, uncited, number):
    raw = BRAHMI_DEMO["raw_answer"]
    assert raw.count(cited) == 1
    out = enforce_cited_body(raw.replace(cited, uncited), BRAHMI_DEMO["source_texts"])
    assert out["moved_to_guidance"] == out["removed_uncited"] == []
    assert out["cited_by_match"]
    assert all(re.findall(r"【(\d+)】", t) == [str(number)] for t in out["cited_by_match"])
    assert _without_markers(out["answer"]) == _without_markers(_brahmi_demo_final())


# ── the Ashwagandha case, with the cited page's text ─────────────────

ASHWAGANDHA_SOURCE = """PROPERTIES AND ACTION
Rasa : Tikta, Kaṣāya
Guṇa : Laghu
Vīrya : Uṣṇa
Vipāka : Madhura
Karma : Balya, Rasāyana, Vājīkaraṇa, Vātakaphāpaha
THERAPEUTIC USES - Kṣaya, Daurbalya, Vātaroga, Śotha, Klaibya
DOSE - 3-6 g of the drug in powder form."""


def test_ashwagandha_caution_not_on_the_cited_page_still_moves():
    out = enforce_cited_body(RESPONSE_INLINE_CAUTION, [ASHWAGANDHA_SOURCE])
    assert out["moved_to_guidance"] == [
        "It should be avoided during pregnancy and used with caution alongside thyroid medication."]
    assert out["removed_uncited"] == ["It is one of the best-known adaptogens in the world."]
    assert "| **Vīrya** (potency) | Uṣṇa (hot) |" in _body(out["answer"])


def test_ashwagandha_demo_answer_is_unchanged_with_the_cited_page():
    assert enforce_cited_body(RESPONSE_DEMO_RUN, [ASHWAGANDHA_SOURCE]) == enforce_cited_body(RESPONSE_DEMO_RUN)
