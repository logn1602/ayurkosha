"""
AyurKosha — Citation Verification
Parses citation markers from generated answers and verifies each one.

Claude is instructed (see src/generation/prompts.py) to cite every claim with
【N】 matching a source number in the context block. This module is the
grounding check: it never trusts a citation number just because Claude wrote
it — every 【N】 is checked against the real `sources` list produced by
src/context/builder.py, and any number outside that range is stripped from
the answer and reported rather than silently left in place.

enforce_cited_body() then keeps uncited text out of the answer body. List
items and tables under a cited lead-in, or above a line holding only the
citation, count as cited. Uncited text that closely matches a passage the
model saw takes that passage's citation. Any other safety caution moves to a
section labeled "General guidance (not from the cited sources)", and other
uncited text is removed and reported.

Build this in: Phase 4, Step 8
"""

from __future__ import annotations

import re
from typing import Any

from src.generation.safety import _PRACTITIONER_DISCLAIMER, _match_form, find_mentioned_herbs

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

# Uncited text with one of these cues is a safety caution: it moves to the
# General guidance section instead of being removed. Cues match at the start
# of a word, so "toxic" finds "toxicity" but not "antitoxic". A strong cue
# counts anywhere. A topic word counts only in prose: an entry of a property or
# action list ("**Prajāsthāpana** (supports pregnancy)", a table row) names
# what the herb does, so it needs a strong cue to be a caution.
_STRONG_CUES = (
    r"contraindicat", r"cautio", r"precaution", r"avoid", r"(?<!anti-)toxic", r"interact",
    r"overdos", r"side[\s-]+effect", r"adverse", r"consult", r"supervis", r"warn", r"unsafe",
    r"not\s+(?:recommended|advised|advisable|safe)", r"(?:should|must|do)\s+not",
    r"(?:shouldn|mustn|don)['’]t",
)
_TOPIC_CUES = (r"pregnan", r"practitioner", r"physician", r"doctor", r"allerg", r"lactat",
               r"breastfe", r"medication", r"risk")
_STRONG_RE = re.compile(r"\b(?:" + "|".join(_STRONG_CUES) + r")", re.IGNORECASE)
_TOPIC_RE = re.compile(r"\b(?:" + "|".join(_TOPIC_CUES) + r")", re.IGNORECASE)
# A heading that makes what is under it a caution ("## Precautions", "**Safety**").
_SAFETY_HEADING_RE = re.compile(r"\b(?:" + "|".join(_STRONG_CUES + (r"safe",)) + r")", re.IGNORECASE)
# An entry of a property or action list: a term of one to three words, then a
# gloss in brackets, after a colon or a dash, or nothing.
_ENTRY_RE = re.compile(
    r"^(?P<head>[^\W\d_][\w'’-]*(?:\s+[^\W\d_][\w'’-]*){0,2})\s*(?:$|[.;,]$|\(|:|[-\u2013\u2014]\s)")
_BOLD_TERM_RE = re.compile(r"\*\*([^*\n]+?)\*\*")
# Text found in a cited source: at least this share of its list terms, or of
# its words, occurs in one cited source.
_MIN_TERMS, _TERM_SHARE = 3, 0.6
_MIN_WORDS, _WORD_SHARE = 3, 0.8
_STOPWORDS = frozenset(
    "the and for with are was were has have had its this that these those from into than then also "
    "can may should must not been being which who when where what does did use used any all but "
    "out they them their there you your his her she him during before after about such other more "
    "most some very only over under between each both".split())

# Uncited text closely matches a passage when at least two thirds of its words
# (two or more) occur in one sentence or line of it, or in a run of adjacent
# ones (see _Passage.hits), with the same negation. A run of three or more list
# entries matches when at least 80% of their terms occur in one line or two
# ("Karma : Vātahara, Kaphahara, ..." wrapped over two lines); a table, when
# every body row matches.
_MIN_MATCHED, _MATCH_SHARE = 2, 2 / 3
_MIN_HEADS, _HEAD_SHARE = 3, 0.8
_SEGMENT_RE = re.compile(r"(?<=[.!?;])\s+|\n+")
_NEGATION_RE = re.compile(r"\b(?:not|no|never|non|without|nor|cannot|neither)\b|n['’]t\b", re.IGNORECASE)
_GLOSS_RE = re.compile(r"\((?:[^()\s]+\s*){1,3}\)")
_TABLE_RULE_RE = re.compile(r"\s*\|?[\s:|-]*")
ALSO_IN_SOURCES_HEADING = "**Also stated in the sources:**"
CAUTIONS_IN_SOURCES_HEADING = "**Cautions stated in the sources:**"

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
                  "vv", "no", "fig", "dr", "st", "sl", "ed", "eds", "trans",
                  # botanical names: "(Linn.) Wettst., syn. ... (Fam. Scrophulariaceae)"
                  "syn", "fam", "var", "subsp", "ssp", "sp", "spp", "cv", "linn", "al", "ca"}
_INITIALS_RE = re.compile(r"(?:\w\.)+\w")  # "H.B", "e.g"
_CLOSERS = ")]\"'”’*_"
_OPENERS = "*_\"'“‘`"  # not ( or [: "Thoms. (Fam. X)" goes on, it doesn't start a sentence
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
    """Whether the period at ``dot`` ends an abbreviation ("e.g.", "p. 40", "Ch.", "H.B.")."""
    m = re.search(r"(\w[\w.]*)$", text[:dot])
    if not m:
        return False
    word = m.group(1).lower()
    return len(word) == 1 or word in _ABBREVIATIONS or bool(_INITIALS_RE.fullmatch(word))


def _bracket_depths(text: str) -> list[int]:
    """How many ( or [ are open before each position, counted within its line."""
    depths, depth = [], 0
    for ch in text:
        if ch == "\n":
            depth = 0
        depths.append(depth)
        if ch in "([":
            depth += 1
        elif ch in ")]" and depth:
            depth -= 1
    return depths


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence in ``text``.

    A sentence ends at . ! or ? followed by whitespace and a capital letter.
    Markers right after the punctuation ("…(aphrodisiac). 【1】") belong to the
    sentence before them. Abbreviations don't end a sentence, nor does
    punctuation inside brackets ("(Linn.)", "(Fam. Scrophulariaceae)"), nor a
    stop followed by an opening bracket. Splitting too little only keeps a
    sentence whole; splitting too much would cut a cited sentence apart.
    """
    spans: list[tuple[int, int]] = []
    start, pos, n = 0, 0, len(text)
    depths = _bracket_depths(text)
    while (m := _END_PUNCT_RE.search(text, pos)) is not None:
        pos = end = m.end()
        if depths[m.start()] or (text[end - 1] == "." and _is_abbreviation(text, end - 1)):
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
    """Ends in a colon, before or after its markers ("actions 【4】:", "actions: 【4】")."""
    return _plain(_CITATION_RE.sub("", sentence)).endswith(":")


def _is_entry(snippet: str) -> bool:
    """A table, an entry of a term list, or prose listing two or more "**term** (gloss)"."""
    plain = _plain(_CITATION_RE.sub("", snippet))
    return (snippet.startswith("|") or bool(_ENTRY_RE.match(plain))
            or len(re.findall(r"\*\*[^*\n]+\*\*\s*\(", snippet)) >= 2)


def _is_caution(snippet: str) -> bool:
    if _STRONG_RE.search(snippet):
        return True
    return not _is_entry(snippet) and bool(_TOPIC_RE.search(snippet))


def _head_terms(snippet: str) -> list[str]:
    """The terms a list entry or table names: bold terms, an entry's head, a row's first cell."""
    terms = _BOLD_TERM_RE.findall(snippet)
    if snippet.startswith("|"):
        for row in snippet.split("\n"):
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if cells and not re.fullmatch(r"[\s:-]*", cells[0]):
                terms.append(cells[0])
    elif m := _ENTRY_RE.match(_plain(_CITATION_RE.sub("", snippet))):
        terms.append(m.group("head"))
    return [form for t in terms if (form := _match_form(_plain(t)))]


def _words(snippet: str) -> list[str]:
    forms = (_match_form(w) for w in re.findall(r"[^\W\d_]+", _CITATION_RE.sub(" ", snippet)))
    return [f for f in forms if len(f) >= 3 and f not in _STOPWORDS]


def _found_in_sources(group: list[str], sources: list[str]) -> bool:
    """Whether a cited source contains this text: most of its list terms, or nearly all its words.

    ``sources`` holds each cited source's text in ``_match_form``, padded with spaces.
    """
    terms = list(dict.fromkeys(t for s in group for t in _head_terms(s)))
    words = list(dict.fromkeys(w for s in group for w in _words(s)))
    for src in sources:
        if len(terms) >= _MIN_TERMS and sum(f" {t} " in src for t in terms) >= _TERM_SHARE * len(terms):
            return True
        if len(words) >= _MIN_WORDS and sum(f" {w} " in src for w in words) >= _WORD_SHARE * len(words):
            return True
    return False


class _Passage:
    """A passage the model saw, cut into sentences and lines."""

    def __init__(self, number: int, text: str, cited: bool) -> None:
        self.number = number
        self.cited = cited
        self.herbs = set(find_mentioned_herbs(text))
        segments = [s for s in _SEGMENT_RE.split(text) if s and s.strip()]
        # (content words, negated) per segment, and each segment and adjacent pair as padded text.
        self.segments = [(set(_words(s)), bool(_NEGATION_RE.search(s))) for s in segments]
        self.lines = [f" {_match_form(w)} " for w in
                      segments + [f"{a} {b}" for a, b in zip(segments, segments[1:])]]

    def hits(self, words: set[str], negated: bool) -> int:
        """The most of ``words`` one run of adjacent segments holds, with the same negation.

        A run is one or two segments, or more while it holds at most twice as
        many words as ``words``, so a long sentence wrapped over many lines of
        the passage can match and a short one can't gather words from far apart.
        """
        best = 0
        for i in range(len(self.segments)):
            found: set[str] = set()
            negation = False
            for j in range(i, len(self.segments)):
                seg_words, seg_negated = self.segments[j]
                if j - i >= 2 and len(found | seg_words) > 2 * len(words):
                    break
                found |= seg_words
                negation = negation or seg_negated
                if negation == negated:
                    best = max(best, len(words & found))
        return best


def _herbs_agree(named: set[str], passage: _Passage, subject: set[str]) -> bool:
    """Whether the passage can be about what the text is about.

    Every herb the text names must be named in the passage. Text that names
    none is about the answer's herbs, so the passage must name one of them.
    A passage that names no herb can't be told apart and is allowed.
    """
    if not passage.herbs:
        return True
    return named <= passage.herbs if named else bool(passage.herbs & subject)


def _matches(words: set[str], negated: bool, passage: _Passage) -> int:
    """How many of ``words`` the passage holds in one run, if that is a close match, else 0."""
    if len(words) < _MIN_MATCHED:
        return 0
    hits = passage.hits(words, negated)
    return hits if hits >= _MIN_MATCHED and hits >= _MATCH_SHARE * len(words) else 0


def _close_match(snippet: str, passages: list[_Passage], subject: set[str]) -> int | None:
    """The number of the passage ``snippet`` closely matches, cited passages first, or None."""
    words = set(_words(snippet))
    negated = bool(_NEGATION_RE.search(_CITATION_RE.sub(" ", snippet)))
    named = set(find_mentioned_herbs(snippet))
    best: tuple[tuple, int] | None = None
    for passage in passages:
        if _herbs_agree(named, passage, subject) and (hits := _matches(words, negated, passage)):
            key = (not passage.cited, -hits / len(words), passage.number)
            if best is None or key < best[0]:
                best = (key, passage.number)
    return best[1] if best else None


def _term_list_match(heads: list[str], text: str, passages: list[_Passage],
                     subject: set[str]) -> tuple[int, list[bool]] | None:
    """The passage whose one line (or two) holds at least 80% of ``heads``, and which heads it holds."""
    named = set(find_mentioned_herbs(text))
    best: tuple[tuple, int, list[bool]] | None = None
    for passage in passages:
        if not _herbs_agree(named, passage, subject):
            continue
        for padded in passage.lines:
            hits = [f" {h} " in padded for h in heads]
            if sum(hits) >= _HEAD_SHARE * len(heads):
                key = (not passage.cited, -sum(hits), passage.number)
                if best is None or key < best[0]:
                    best = (key, passage.number, hits)
    return (best[1], best[2]) if best else None


def _table_match(table: str, passages: list[_Passage], subject: set[str]) -> int | None:
    """The passage that closely matches every body row of ``table``, short glosses aside.

    A gloss is a bracket of up to three words ("Tikta (bitter)"), the model's
    translation of a term the passage gives in Sanskrit.
    """
    rows = [r for r in table.split("\n") if r.strip()]
    if len(rows) >= 2 and _TABLE_RULE_RE.fullmatch(rows[1]):
        rows = rows[2:]  # the header row and the rule under it
    rows = [(set(_words(_GLOSS_RE.sub(" ", r))), bool(_NEGATION_RE.search(r)))
            for r in rows if not _TABLE_RULE_RE.fullmatch(r)]
    if not rows:
        return None
    named = set(find_mentioned_herbs(table))
    for passage in passages:
        if _herbs_agree(named, passage, subject) and all(_matches(w, n, passage) for w, n in rows):
            return passage.number
    return None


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

    @property
    def indent(self) -> int:
        """A list item's indentation (spaces before its marker)."""
        return len(self.prefix) - len(self.prefix.lstrip())

    def render(self) -> str:
        return self.prefix + self.text


def _split_guidance(lines: list[str]) -> tuple[list[str], list[str]]:
    """Separate the model's General guidance section(s) from the rest.

    A section runs from its heading to the next heading, a Sources heading, a
    horizontal rule or the end. Returns (body lines, guidance items).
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
        if inside and (_is_heading(line) or _SOURCES_HEADING_RE.match(line) or _HR_RE.match(line)):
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


def _list_after(units: list[_Unit], i: int) -> list[int]:
    """The list items and tables right after unit i; under a list item, only those nested in it."""
    out, j = [], i + 1
    while j < len(units) and units[j].kind in ("item", "table", "blank"):
        u = units[j]
        if units[i].kind == "item" and u.kind == "item" and u.indent <= units[i].indent:
            break
        if u.kind != "blank":
            out.append(j)
        j += 1
    return out


def _list_before(units: list[_Unit], i: int) -> list[int]:
    """The run of list items and tables right before unit i."""
    out, j = [], i - 1
    while j >= 0 and units[j].kind in ("item", "table", "blank"):
        if units[j].kind != "blank":
            out.append(j)
        j -= 1
    return out


def _inherit_citations(units: list[_Unit]) -> set[int]:
    """List items and tables that take the citation of their lead-in or of a citation line.

    A cited lead-in ("...the following actions 【4】:") covers the list or table
    it introduces. A line that starts with a marker ("【4】" alone, or "【1】
    *(p. 40)*") covers the list or table right above it.
    """
    covered: set[int] = set()
    for i, unit in enumerate(units):
        if unit.kind not in ("para", "item") or not unit.spans:
            continue
        s, e = unit.spans[-1]
        last = unit.text[s:e]
        if _is_lead_in(last) and _CITATION_RE.search(last):
            covered.update(_list_after(units, i))
        if unit.kind == "para" and _plain(unit.text).startswith("【"):
            covered.update(_list_before(units, i))
    return covered


def _attach(unit: _Unit, j: int, number: int) -> str:
    """Put 【number】 after span j of ``unit``, mark it kept, and return the span as it now reads."""
    s, e = unit.spans[j]
    marker = f" 【{number}】"
    unit.text = unit.text[:e] + marker + unit.text[e:]
    unit.spans = unit.spans[:j] + [(s, e + len(marker))] + [
        (a + len(marker), b + len(marker)) for a, b in unit.spans[j + 1:]]
    unit.status[j] = "keep"
    unit.gone = False
    return " ".join(unit.text[s:e + len(marker)].split())


def _uncited_runs(units: list[_Unit]) -> list[list[_Unit]]:
    """Runs of list items with nothing cited in them, blank lines skipped."""
    runs: list[list[_Unit]] = []
    current: list[_Unit] = []
    for unit in units:
        if unit.kind == "blank":
            continue
        if unit.kind == "item" and unit.gone:
            current.append(unit)
            continue
        if current:
            runs.append(current)
        current = []
    if current:
        runs.append(current)
    return runs


def _cite_by_match(units: list[_Unit], passages: list[_Passage], subject: set[str]) -> list[str]:
    """Give uncited text that closely matches a passage that passage's citation.

    First runs of uncited list entries whose terms a passage lists together,
    then uncited tables (the citation goes on a line under the table), then
    each uncited sentence. Returns the text that took a citation.
    """
    cited: list[str] = []
    for run in _uncited_runs(units):
        entries = [(u, heads[0]) for u in run
                   if not _STRONG_RE.search(u.text) and (heads := _head_terms(u.text))]
        if len(entries) < _MIN_HEADS:
            continue
        match = _term_list_match([h for _, h in entries], " ".join(u.text for u, _ in entries),
                                 passages, subject)
        if match:
            number, hits = match
            cited.extend(_attach(u, 0, number) for (u, _), hit in zip(entries, hits) if hit)
    tables: list[str] = []
    for i in range(len(units) - 1, -1, -1):  # last to first, so inserting keeps the indices right
        unit = units[i]
        if unit.kind == "table" and unit.gone and (number := _table_match(unit.text, passages, subject)):
            unit.status = ["keep"] * len(unit.spans)
            unit.gone = False
            line = _Unit("para", f"【{number}】")
            line.spans, line.status = [(0, len(line.text))], ["keep"]
            units[i + 1:i + 1] = [_Unit("blank", ""), line]
            tables.append(f"{unit.text}\n\n{line.text}")
    cited.extend(reversed(tables))
    for unit in units:
        if unit.kind not in ("para", "item"):
            continue
        for j in range(len(unit.spans)):
            if unit.status[j] != "cut":
                continue
            s, e = unit.spans[j]
            if (number := _close_match(unit.text[s:e], passages, subject)) is not None:
                cited.append(_attach(unit, j, number))
    return cited


def _insert_before_sources(units: list[_Unit], heading: str, items: list[str]) -> None:
    """Add a headed list to the body, above its Sources list and the rule before it, else at the end."""
    k = next((i for i, u in enumerate(units)
              if u.kind == "heading" and _SOURCES_HEADING_RE.match(u.text)), len(units))
    j = k
    while j > 0 and units[j - 1].kind == "blank":
        j -= 1
    if k < len(units) and j > 0 and units[j - 1].kind == "hr":
        j -= 1
        while j > 0 and units[j - 1].kind == "blank":
            j -= 1
    new = [_Unit("blank", ""), _Unit("heading", heading)]
    new += [_Unit("item", item, "- ") for item in items]
    units[j:j] = new + [_Unit("blank", "")]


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


def enforce_cited_body(answer: str, source_texts: list[str] | None = None) -> dict[str, Any]:
    """Keep only cited text in the answer body.

    Run after verify_citations, so a sentence whose only marker was stripped
    as hallucinated counts as uncited. Every sentence, list item and table in
    the body needs a 【N】 marker. List items and tables take the citation of
    a cited lead-in above them or of a line starting with a marker right
    below them. Exempt: headings, a lead-in ending in ":" whose content
    stays, statements that the sources don't cover something, and the
    practitioner disclaimer (moved to the end). An uncited safety caution
    moves to the General guidance section, after the model's own items; other
    uncited text is removed. A lead-in and its list, or a run of uncited list
    items, go together: all moved if any part is a caution or they sit under
    a safety heading. A leading "However," and the like is dropped from moved
    text, and from cited text whose preceding sentence was taken out.

    With ``source_texts`` (the text of each passage the model saw, 【N】 =
    source_texts[N-1]), uncited text that closely matches a passage takes its
    citation instead (see _close_match and _term_list_match), cited passages
    first. That includes items of the model's own General guidance section,
    which move into the body under a heading of their own. Of what is left, a
    safety caution is never removed: it goes in the General guidance section.
    Other text a cited source contains doesn't, since that section says it is
    not from them: a model's guidance item or a list under a safety heading
    that a cited source contains is removed.

    Returns:
        {
            "answer": the body, then the General guidance section if it has
                items, then the disclaimer if the model wrote it,
            "general_guidance": the items in that section,
            "moved_to_guidance": uncited body text moved there,
            "removed_uncited": uncited text removed,
            "cited_by_match": uncited text that took a passage's citation,
                as it now reads,
        }
    """
    text, n_disclaimers = _DISCLAIMER_RE.subn("", answer)
    body_lines, guidance = _split_guidance(text.split("\n"))
    units = _parse_units(body_lines)

    for unit in units:
        if unit.kind == "table":
            unit.spans = [(0, len(unit.text))]
        elif unit.kind in ("para", "item"):
            unit.spans = _sentence_spans(unit.text)
    inherited = _inherit_citations(units)

    for i, unit in enumerate(units):
        if unit.kind == "table" or i in inherited:
            cited = i in inherited or bool(_CITATION_RE.search(unit.text))
            unit.status = ["keep" if cited else "cut"] * len(unit.spans)
        elif unit.kind in ("para", "item"):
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

    cited_numbers = {int(n) for n in _CITATION_RE.findall(answer)}
    passages: list[_Passage] = []
    subject: set[str] = set()
    cited_by_match: list[str] = []
    if source_texts:
        passages = sorted((_Passage(n, t, n in cited_numbers) for n, t in enumerate(source_texts, 1)
                           if t and t.strip()), key=lambda p: (not p.cited, p.number))
        subject = set(find_mentioned_herbs(answer))
        cited_by_match = _cite_by_match(units, passages, subject)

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
    # Each group remembers the heading it sits under.
    groups: list[tuple[list[str], str]] = []
    open_group = False
    heading = ""
    for unit in units:
        if unit.kind == "blank":
            continue
        if unit.kind == "heading":
            heading = unit.text
        cut = [span for span, st in zip(unit.spans, unit.status) if st == "cut"]
        if not cut:
            open_group = False
            continue
        snippets = [unit.text[s:e].strip() if unit.kind == "table"
                    else _drop_connective(" ".join(unit.text[s:e].split())) for s, e in cut]
        if unit.gone and unit.kind in ("item", "table"):
            if open_group:
                groups[-1][0].extend(snippets)
            else:
                groups.append((snippets, heading))
            open_group = True
        else:
            groups.extend(([snippet], heading) for snippet in snippets)
            last = unit.spans[-1]
            open_group = cut[-1] == last and _is_lead_in(unit.text[last[0]:last[1]])
        if not unit.gone:
            unit.text = _cut(unit.text, cut)
            if unit.status[0] == "cut":  # what remains used to follow a removed sentence
                unit.text = _drop_connective(unit.text)

    # The model's own guidance items: one that closely matches a passage moves
    # into the body with its citation.
    to_body: list[str] = []
    own: list[str] = []
    for item in guidance:
        number = None if item.startswith("|") else _close_match(item, passages, subject)
        if number is None:
            own.append(item)
        else:
            to_body.append(f"{item} 【{number}】")
    cited_by_match.extend(to_body)
    cited_numbers.update(int(n) for text in cited_by_match for n in _CITATION_RE.findall(text))

    cited_sources = []
    if source_texts:
        cited_sources = [f" {_match_form(source_texts[n - 1])} " for n in sorted(cited_numbers)
                         if 1 <= n <= len(source_texts)]

    def from_sources(texts: list[str]) -> bool:
        return bool(cited_sources) and _found_in_sources(texts, cited_sources)

    # A safety caution is never removed. Text that is a caution only because
    # of the heading it sits under is removed if a cited source contains it.
    moved: list[str] = []
    removed: list[str] = []
    for group, under in groups:
        if any(_is_caution(g) for g in group):
            moved.extend(group)
        elif _SAFETY_HEADING_RE.search(_plain(under)) and not from_sources(group):
            moved.extend(group)
        else:
            removed.extend(group)
    guidance = [g for g in own if _is_caution(g) or not from_sources([g])]
    removed.extend(g for g in own if g not in guidance)

    if to_body:
        heading = (CAUTIONS_IN_SOURCES_HEADING if all(_is_caution(t) for t in to_body)
                   else ALSO_IN_SOURCES_HEADING)
        _insert_before_sources(units, heading, to_body)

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
        "cited_by_match": cited_by_match,
    }
