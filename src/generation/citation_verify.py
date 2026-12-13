"""
AyurKosha — Citation Verification
Parses citation markers from generated answers and verifies each one.

Claude is instructed (see src/generation/prompts.py) to cite every claim with
【N】 matching a source number in the context block. This module is the
grounding check: it never trusts a citation number just because Claude wrote
it — every 【N】 is checked against the real `sources` list produced by
src/context/builder.py, and any number outside that range is stripped from
the answer and reported rather than silently left in place.

enforce_cited_body() then keeps uncited text out of the answer body: a safety
caution the sources don't state moves to a section labeled "General guidance
(not from the cited sources)", and other uncited text is removed and reported.

Build this in: Phase 4, Step 8
"""

from __future__ import annotations

import re
from typing import Any

from src.generation.safety import _PRACTITIONER_DISCLAIMER, _SAFETY_KEYWORDS

_CITATION_RE = re.compile(r"【(\d+)】")


def verify_citations(answer: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify and clean 【N】 citation markers in a generated answer.

    Args:
        answer: Raw generated answer text, possibly containing 【N】 markers.
        sources: The sources list from src/context/builder.py — `sources[i]`
            corresponds to citation number `i + 1`.

    Returns:
        {
            "answer": cleaned answer text (hallucinated markers removed),
            "used_sources": sources actually cited, in citation-number order,
            "hallucinated_citations": sorted list of citation numbers that
                appeared in the answer but don't map to a real source,
        }
    """
    valid_numbers = set(range(1, len(sources) + 1))
    used: set[int] = set()
    hallucinated: set[int] = set()

    def _strip_invalid(match: re.Match) -> str:
        n = int(match.group(1))
        if n in valid_numbers:
            used.add(n)
            return match.group(0)
        hallucinated.add(n)
        return ""

    cleaned = _CITATION_RE.sub(_strip_invalid, answer)

    return {
        "answer": cleaned,
        "used_sources": [sources[n - 1] for n in sorted(used)],
        "hallucinated_citations": sorted(hallucinated),
    }


# ── keeping uncited text out of the answer body ──────────────────────
#
# The prompt asks for a citation on every sentence of the answer body and for
# any general safety caution the sources don't state to go in a labeled
# section. The model doesn't always comply, so enforce_cited_body() checks
# after generation: body text with no 【N】 is taken out. A safety caution moves
# to the labeled section; any other uncited text is removed. Both are returned
# so callers can report them.

GENERAL_GUIDANCE_HEADING = "General guidance (not from the cited sources):"

# An uncited sentence containing one of these is a safety caution: it moves to
# the General guidance section instead of being removed.
_GUIDANCE_KEYWORDS = _SAFETY_KEYWORDS + (
    "consult", "supervis", "practitioner", "physician", "doctor", "warning",
    "not recommended", "should not", "must not", "allerg", "lactat",
    "breastfeed", "medication", "risk",
)

_GUIDANCE_HEADING_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?[*_]*\s*general guidance\b\s*(?:\([^)\n]*\))?\s*[*_]*\s*(?::|$)[*_\s]*",
    re.IGNORECASE,
)
_SOURCES_HEADING_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?[*_]*\s*(?:sources(?:\s+used)?|references)\s*[*_]*\s*:?\s*[*_]*\s*$",
    re.IGNORECASE,
)
_MD_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+\S")
_BOLD_LINE_RE = re.compile(r"^\s*(\*\*|__)(?P<text>[^*_\n]+?)\1\s*:?\s*$")
_HR_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
_TABLE_RE = re.compile(r"^\s*\|")
_LIST_RE = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+")
_WORD_RE = re.compile(r"\w")
# A linking word that leans on the sentence before it. Dropped when that
# sentence was taken out, so the text that remains doesn't start mid-thought.
_CONNECTIVE_RE = re.compile(
    r"^(?:however|also|additionally|moreover|furthermore|in addition|therefore|thus|hence|"
    r"nevertheless|similarly|likewise|that said|in contrast|by contrast),\s+",
    re.IGNORECASE,
)

# A statement that the sources don't cover something ("The provided sources do
# not state a dose.") is not a claim, so it may stay in the body uncited.
_SOURCES_NOUN = r"(?:sources?|passages?|excerpts?|context|documents?|texts?|material)"
_SOURCES_REF = (r"(?:\b(?:provided|retrieved|given|supplied|available|cited|above|these)\s+"
                r"(?:\w+\s+)?" + _SOURCES_NOUN + r"|\bthe\s+(?:sources?|passages?|excerpts?|context)\b)")
_NOT_GIVEN_VERB = (r"(?:contain|cover|mention|include|address|provide|specify|state|describe|"
                   r"discuss|give|list|say|offer|report|have)")
_SOURCE_LIMITATION_RE = re.compile(
    r"(?:" + _SOURCES_REF + r"[^.!?]*?\b(?:(?:do|does|did)\s+not|don't|doesn't|didn't)\s+" + _NOT_GIVEN_VERB
    + r"|" + _SOURCES_REF + r"[^.!?]*?\b(?:contain|provide|give|include)s?\s+no\b"
    + r"|" + _SOURCES_REF + r"[^.!?]*?\b(?:are|is)\s+(?:insufficient|silent)\b"
    + r"|\bnot\s+(?:covered|mentioned|stated|addressed|described|specified|discussed|found|given|provided|included)"
      r"\s+(?:in|by)\s+" + _SOURCES_REF
    + r"|\b(?:i|we)\s+(?:am|are)\s+(?:unable|not able)\b|\b(?:i|we)\s+(?:cannot|can't|can not|could not|couldn't)\b)",
    re.IGNORECASE,
)

# Sentence splitting.
_END_PUNCT_RE = re.compile(r"[.!?]+")
_ABBREVIATIONS = {"e.g", "i.e", "etc", "vs", "viz", "cf", "approx", "ch", "vol", "pp",
                  "vv", "no", "fig", "dr", "st", "sl", "ed", "eds", "trans"}
_CLOSERS = ")]\"'”’*_"
_OPENERS = "*_\"'“‘([`"
_TRAILING_MARKERS_RE = re.compile(r"(?:\s*【\d+】)+[)\]*_.,;]*")

# The practitioner disclaimer as safety.py writes it, allowing any line breaks,
# emphasis or quotes between its words and "(Vaidya)" left out.
_SEP = r"[\s*_\"“”>]+"
_DISCLAIMER_RE = re.compile(
    r"[*_\"“”>]*"
    + _SEP.join(
        rf"(?:\(Vaidya\){_SEP})?{re.escape(word)}" if word == "guidance." else re.escape(word)
        for word in _PRACTITIONER_DISCLAIMER.split() if word != "(Vaidya)")
    + r"[*_\"“”]*",
    re.IGNORECASE,
)


def _is_abbreviation(text: str, dot: int) -> bool:
    """Whether the period at ``dot`` ends an abbreviation ("e.g.", "p. 40", "Ch.")."""
    m = re.search(r"(\w[\w.]*)$", text[:dot])
    if not m:
        return False
    word = m.group(1).lower()
    return len(word) == 1 or word in _ABBREVIATIONS


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence in ``text``.

    A sentence ends at . ! or ? followed by whitespace and a capital letter.
    Markers right after the punctuation ("…(aphrodisiac). 【1】") belong to the
    sentence before them. Abbreviations don't end a sentence.
    """
    spans: list[tuple[int, int]] = []
    start, pos, n = 0, 0, len(text)
    while (m := _END_PUNCT_RE.search(text, pos)) is not None:
        pos = end = m.end()
        if text[end - 1] == "." and _is_abbreviation(text, end - 1):
            continue
        while end < n and text[end] in _CLOSERS:
            end += 1
        if mk := _TRAILING_MARKERS_RE.match(text, end):
            end = mk.end()
        pos = max(pos, end)
        if end >= n or not text[end].isspace():
            continue
        nxt = end
        while nxt < n and text[nxt].isspace():
            nxt += 1
        first = nxt
        while first < n and text[first] in _OPENERS:
            first += 1
        if first < n and text[first].isupper():
            spans.append((start, end))
            start = nxt
    tail = text[start:].rstrip()
    if tail.strip():
        spans.append((start, start + len(tail)))
    return spans


def _plain(text: str) -> str:
    """``text`` without markdown emphasis and outer whitespace."""
    return re.sub(r"[*_`]", "", text).strip()


def _is_heading(line: str) -> bool:
    """A markdown heading, or a short bold-only line that doesn't end a sentence."""
    if _MD_HEADING_RE.match(line):
        return True
    m = _BOLD_LINE_RE.match(line)
    if not m:
        return False
    inner = m.group("text").strip().rstrip(":").strip()
    return bool(inner) and inner[-1] not in ".!?" and len(inner.split()) <= 12


def _is_lead_in(sentence: str) -> bool:
    return _plain(sentence).endswith(":")


def _is_guidance(text: str) -> bool:
    low = text.lower()
    return any(kw in low for kw in _GUIDANCE_KEYWORDS)


class _Unit:
    """One block of the answer body: a heading, rule, table, list item or paragraph."""

    def __init__(self, kind: str, text: str, prefix: str = "") -> None:
        self.kind = kind      # blank | heading | hr | table | item | para
        self.text = text      # a list item's text after its marker; otherwise the lines
        self.prefix = prefix  # a list item's marker, e.g. "- " or "2. "
        self.spans: list[tuple[int, int]] = []
        self.status: list[str] = []  # per span: keep | cut | lead (an uncited lead-in)
        self.gone = False

    @property
    def level(self) -> int:
        """Heading depth: 1 to 6 for "#" headings, then bold-line headings, then list headings."""
        if m := re.match(r"^\s{0,3}(#{1,6})\s", self.text):
            return len(m.group(1))
        return 8 if _LIST_RE.match(self.text) else 7

    def render(self) -> str:
        return self.prefix + self.text


def _split_guidance(lines: list[str]) -> tuple[list[str], list[str]]:
    """Separate the model's General guidance section(s) from the rest.

    A section runs from its heading to the next heading, a Sources heading or
    the end. Returns (body lines, guidance items).
    """
    body: list[str] = []
    items: list[str] = []
    inside = False
    for line in lines:
        if m := _GUIDANCE_HEADING_RE.match(line):
            inside = True
            if rest := line[m.end():].strip():
                items.append(rest)
            continue
        if inside and (_is_heading(line) or _SOURCES_HEADING_RE.match(line)):
            inside = False
        if not inside:
            body.append(line)
        elif _TABLE_RE.match(line) and items and items[-1].startswith("|"):
            items[-1] += "\n" + line.strip()
        elif line.strip():
            items.append(_LIST_RE.sub("", line, count=1).strip())
    return body, items


def _parse_units(lines: list[str]) -> list[_Unit]:
    units: list[_Unit] = []
    for line in lines:
        if not line.strip():
            units.append(_Unit("blank", ""))
        elif _HR_RE.match(line):
            units.append(_Unit("hr", line))
        elif _is_heading(line):
            units.append(_Unit("heading", line))
        elif _TABLE_RE.match(line):
            if units and units[-1].kind == "table":
                units[-1].text += "\n" + line
            else:
                units.append(_Unit("table", line))
        elif m := _LIST_RE.match(line):
            content = line[m.end():]
            if _is_heading(content):  # "1. **Ashwagandha Churna**"
                units.append(_Unit("heading", line))
            else:
                units.append(_Unit("item", content, m.group(0)))
        elif units and units[-1].kind == "para":
            units[-1].text += "\n" + line
        else:
            units.append(_Unit("para", line))
    return units


def _neighbour(units: list[_Unit], i: int, step: int) -> _Unit | None:
    """The nearest non-blank unit before (step=-1) or after (step=1) index i."""
    j = i + step
    while 0 <= j < len(units):
        if units[j].kind != "blank":
            return units[j]
        j += step
    return None


def _introduced(units: list[_Unit], i: int) -> list[_Unit]:
    """What the lead-in ending unit i introduces: the list or table after it, or the next paragraph."""
    j = i + 1
    while j < len(units) and units[j].kind == "blank":
        j += 1
    if j >= len(units) or units[j].kind in ("heading", "hr"):
        return []
    if units[j].kind not in ("item", "table"):
        return [units[j]]
    run = []
    while j < len(units) and units[j].kind in ("item", "table", "blank"):
        if units[j].kind != "blank":
            run.append(units[j])
        j += 1
    return run


def _table_is_cited(units: list[_Unit], i: int) -> bool:
    """A marker in the table, on the line right below it, or in its cited lead-in."""
    if _CITATION_RE.search(units[i].text):
        return True
    after, before = _neighbour(units, i, 1), _neighbour(units, i, -1)
    if after is not None and _plain(after.text).startswith("【"):
        return True
    return (before is not None and before.kind in ("para", "item")
            and _is_lead_in(before.text) and bool(_CITATION_RE.search(before.text)))


def _cut(text: str, spans: list[tuple[int, int]]) -> str:
    """``text`` with ``spans`` removed and the whitespace they leave tidied."""
    for s, e in sorted(spans, reverse=True):
        text = text[:s] + text[e:]
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _drop_connective(text: str) -> str:
    """``text`` without a leading "However," and the like, capitalised."""
    stripped = _CONNECTIVE_RE.sub("", text, count=1)
    return stripped[:1].upper() + stripped[1:] if stripped != text else text


def _drop_empty_headings(units: list[_Unit]) -> list[_Unit]:
    """Drop headings and rules with nothing left under them, last to first.

    A heading is empty when the next thing after it is a rule, the end, or a
    heading at its own level or above ("## A" right before "## B"); a title
    followed by its subheadings is not.
    """
    out: list[_Unit] = []
    for unit in reversed(units):
        nxt = next((u for u in out if u.kind != "blank"), None)
        if unit.kind == "hr" and (nxt is None or nxt.kind == "hr"):
            continue
        if unit.kind == "heading" and (
                nxt is None or nxt.kind == "hr" or (nxt.kind == "heading" and nxt.level <= unit.level)):
            continue
        out.insert(0, unit)
    while out and out[0].kind in ("hr", "blank"):
        out.pop(0)
    return out


def enforce_cited_body(answer: str) -> dict[str, Any]:
    """Keep only cited text in the answer body.

    Run after verify_citations, so a sentence whose only marker was stripped
    as hallucinated counts as uncited. Every sentence, list item and table in
    the body needs a 【N】 marker (a table may have it on the line below).
    Exempt: headings, a lead-in ending in ":" whose content stays, statements
    that the sources don't cover something, and the practitioner disclaimer
    (moved to the end). Uncited text with a safety keyword moves to the General
    guidance section, after the model's own items; other uncited text is
    removed. A lead-in and its list, or a run of uncited list items, go
    together: all moved if any part is a safety caution. A leading "However,"
    and the like is dropped from moved text, and from cited text whose
    preceding sentence was taken out.

    Returns:
        {
            "answer": the body, then the General guidance section if it has
                items, then the disclaimer if the model wrote it,
            "general_guidance": the items in that section,
            "moved_to_guidance": uncited body text moved there,
            "removed_uncited": uncited body text removed,
        }
    """
    text, n_disclaimers = _DISCLAIMER_RE.subn("", answer)
    body_lines, guidance = _split_guidance(text.split("\n"))
    units = _parse_units(body_lines)

    for i, unit in enumerate(units):
        if unit.kind == "table":
            unit.spans = [(0, len(unit.text))]
            unit.status = ["keep" if _table_is_cited(units, i) else "cut"]
        elif unit.kind in ("para", "item"):
            unit.spans = _sentence_spans(unit.text)
            for j, (s, e) in enumerate(unit.spans):
                sentence = unit.text[s:e]
                if (_CITATION_RE.search(sentence) or _SOURCE_LIMITATION_RE.search(sentence)
                        or not _WORD_RE.search(sentence)):
                    unit.status.append("keep")
                elif _is_lead_in(sentence) and j == len(unit.spans) - 1:
                    unit.status.append("lead")
                else:
                    unit.status.append("cut")
        unit.gone = bool(unit.status) and "keep" not in unit.status and "lead" not in unit.status

    # A lead-in stays only if some of what it introduces stays. Last to first,
    # so a lead-in that introduces another lead-in follows it out.
    for i in range(len(units) - 1, -1, -1):
        unit = units[i]
        if "lead" not in unit.status:
            continue
        stays = any(not u.gone for u in _introduced(units, i))
        unit.status = [("keep" if stays else "cut") if st == "lead" else st for st in unit.status]
        unit.gone = "keep" not in unit.status

    # Group what is taken out, so a lead-in and the list it introduces, or a
    # run of uncited list items, are moved or removed together, never split.
    groups: list[list[str]] = []
    open_group = False
    for unit in units:
        if unit.kind == "blank":
            continue
        cut = [span for span, st in zip(unit.spans, unit.status) if st == "cut"]
        if not cut:
            open_group = False
            continue
        snippets = [unit.text[s:e].strip() if unit.kind == "table"
                    else _drop_connective(" ".join(unit.text[s:e].split())) for s, e in cut]
        if unit.gone and unit.kind in ("item", "table"):
            if open_group:
                groups[-1].extend(snippets)
            else:
                groups.append(snippets)
            open_group = True
        else:
            groups.extend([snippet] for snippet in snippets)
            last = unit.spans[-1]
            open_group = cut[-1] == last and _is_lead_in(unit.text[last[0]:last[1]])
        if not unit.gone:
            unit.text = _cut(unit.text, cut)
            if unit.status[0] == "cut":  # what remains used to follow a removed sentence
                unit.text = _drop_connective(unit.text)

    moved: list[str] = []
    removed: list[str] = []
    for group in groups:
        (moved if any(_is_guidance(g) for g in group) else removed).extend(group)

    body = "\n".join(u.render() for u in _drop_empty_headings([u for u in units if not u.gone]))
    body = re.sub(r"\n{3,}", "\n\n", body).strip()

    general = guidance + moved
    parts = [body] if body else []
    if general:
        lines = [GENERAL_GUIDANCE_HEADING]
        lines += [f"\n{item}\n" if item.startswith("|") else f"- {item}" for item in general]
        parts.append("\n".join(lines).strip())
    if n_disclaimers:
        parts.append(_PRACTITIONER_DISCLAIMER)

    return {
        "answer": re.sub(r"\n{3,}", "\n\n", "\n\n".join(parts)),
        "general_guidance": general,
        "moved_to_guidance": moved,
        "removed_uncited": removed,
    }
