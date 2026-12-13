"""Tests for keeping uncited text out of the answer body.

Covers src/generation/citation_verify.enforce_cited_body and its wiring into
generation, the /query pipeline and the eval. Every LLM, Cohere and
Pinecone call is replaced by a fake: nothing here spends API credit.

Run: python -m pytest tests/test_cited_body.py
"""

import re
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
