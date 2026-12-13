# AyurKosha

**The Ayurvedic Knowledge Treasury**: a hybrid search RAG system with verified citations over classical Ayurvedic texts, pharmacopoeia, research literature, and clinical guidelines.

## What It Does

Ask any Ayurvedic question → get a direct, cited answer traceable to the exact source text, chapter, and verse. Every citation is verified. Every formulation includes safety information.

## Architecture

```
Query → Expansion → Semantic + BM25 → RRF Fusion → Cohere Rerank → MMR → Context Assembly → Claude → Citation Verify → Answer
```

**6 RAG patterns implemented** (Graph, Adaptive planned): Hybrid Search, RAG-Fusion, Reranking, Query Transformation, Parent-Child Retrieval, Self-Corrective.

## Corpus

| Work | Edition (source files) | Status |
|---|---|---|
| Sushruta Samhita | Bhishagratna English translation, vols 1 to 3 | indexed |
| Ayurvedic Pharmacopoeia of India (API) | official monographs | indexed |
| Ayurvedic Formulary of India (AFI) | parts 1 and 2 | indexed |
| Ashtanga Hridaya | Vidyanath illustrated (English, Sūtrasthāna) | indexed |
| Ashtanga Hridaya | Srikantha Murthy vol 1 | **excluded pending re-OCR** (`EXCLUDE_AH_SRIKANTHA_MURTHY`, default on) |
| Ashtanga Hridaya | Sanskrit commentaries | **excluded** (`EXCLUDE_AH_SANSKRIT_COMMENTARIES`, default on) |
| Charaka Samhita | P.V. Sharma | **excluded pending re-OCR** (`EXCLUDE_CHARAKA`, default on) |

The excluded volumes have text layers no English query can match:
- **Charaka Samhita**: the English translation was OCR'd with a Devanagari engine, so only the Sanskrit verses are legible.
- **Srikantha Murthy vol 1**: an English book OCR'd with a Hindi engine, so the whole text layer is garbage.
- **Sanskrit commentaries**: legible, but Devanagari-only.

Each comes back by turning its flag off, after re-OCR or once Devanagari queries are supported. Audit numbers are in `docs/corpus_text_fixes.md`.

## Evaluation & Results

Retrieval is scored on whether the right source reaches the 6 passages the model sees: the right book
(work level) and the right page or chapter (passage level). Current pipeline (hybrid search, then Cohere
rerank), scored on 2026-12-13:

| Set | Work Hit@6 | Work MRR@6 | Passage Hit@6 | Passage MRR@6 | Passage Recall@6 |
|---|---|---|---|---|---|
| Main (30 questions, tuned on) | 0.967 | 0.839 | 0.967 | 0.729 | 0.551 |
| Held out (20 questions, never tuned on) | 1.000 | 0.883 | 0.950 | 0.796 | 0.642 |

The held-out set was never tuned on and scores as well as the main set.

**What each part adds** (passage level, 2026-12-13):

| Retrieval | Main MRR@6 | Main Hit@6 | Held-out MRR@6 | Held-out Hit@6 |
|---|---|---|---|---|
| BM25 only | 0.380 | 0.633 | 0.283 | 0.650 |
| Semantic only | **0.775** | 0.867 | 0.762 | 0.850 |
| Hybrid (semantic + BM25, RRF) | 0.648 | 0.900 | 0.637 | 0.850 |
| Hybrid + rerank (current) | 0.729 | **0.967** | **0.796** | **0.950** |

Semantic search does most of the work. BM25 catches exact-term lookups that semantic search misses, like
liquorice root (Mulethi), whose monograph semantic search doesn't find at all. The reranker then gets the
right passage into the top 6 for 29 of 30 main and 19 of 20 held-out questions.

**Known weak spots.** Both are reranker misses, and both count as misses.
- **eval_023** ("How is Kasa (cough) treated in Ayurveda?"): the reranker prefers the Ashtanga Hridaya
  glossary definition of Kasa to the Sushruta treatment chapter, which drops from rank 3 to 11.
- **eval_120** (held out, on the season for eliminating built-up doshas): the right passages are at rank 1
  before reranking, but the reranker moves general treatment text above them and the first falls to rank 8.

Metrics, commands, run folders, resume and run logs: [`docs/evaluation.md`](docs/evaluation.md).

## Grounding & Safety

Every citation is checked against the retrieved sources: **citations that don't map to a real source are stripped and reported**. When the sources don't cover a question, it **says so instead of answering beyond them**. **Text without a citation is kept out of the answer body**. List items and tables under a cited lead-in, or above a line holding only the citation, count as cited. Uncited text that closely matches a passage the model saw gets that passage's citation. Any other safety caution goes under *General guidance (not from the cited sources)*, and other uncited text is removed and reported. A safety caution is never removed.

Example (`scripts/demo_query.py`, 2026-12-12; answer trimmed):

> **Q:** What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha?
>
> According to the Ayurvedic Pharmacopoeia of India, Ashwagandha (*Withania somnifera*) has the following properties: 【1】
>
> | Property | Value |
> |---|---|
> | **Rasa** (taste) | Tikta (bitter), Kaṣāya (astringent) |
> | **Guṇa** (quality) | Laghu (light) |
> | **Vīrya** (potency) | Uṣṇa (hot) |
> | **Vipāka** (post-digestive taste) | Madhura (sweet) |
>
> 【1】
>
> Ashwagandha is described as **Vātakaphāpaha** (pacifies Vāta and Kapha doṣas), **Balya** (strength-promoting), **Rasāyana** (rejuvenating/adaptogenic), and **Vājīkaraṇa** (aphrodisiac). 【1】
>
> **Sources:** 【1】 Ayurvedic Pharmacopoeia of India, p. 40. 1 source cited, 0 hallucinated citations, no uncited text moved or removed.

Rasa Shastra (mineral/metallic) preparations always trigger a supervision warning, and clinical answers close with a qualified-practitioner (Vaidya) disclaimer. Safety Notes, which come from a separate lookup and are often not among the cited sources, show the document and page each one came from.

**Known limitations.**

- Whether an uncited sentence counts as a safety caution (moved to General guidance) or not (removed) is decided by keywords, so it's approximate.
- A close match is word overlap: two thirds of the words in one stretch of the passage, with the same negation, and no herb the passage doesn't name (for a list, 80% of its terms on one line; for a table, every row). It can't tell a faithful paraphrase from one that changes the meaning, and text the model reworded heavily doesn't match and counts as uncited.
- A citation added by match isn't added to the model's own Sources Used list. The sources /query returns include it.
- Safety Notes start from the herb names in the answer. Some herb names are also common words in the texts, so they don't start a lookup on their own: Kushtha (also spelled Kushta), Twak, Vasa, Bala, Amla, Pathya, Krishna (Pippali and Maricha) and Vahni (Chitraka). The herb is found through another of its names, such as the Latin binomial the answers are asked to include.
- "Madhuka" is listed as a Sanskrit name of Yashtimadhu (licorice), but the Pharmacopoeia also has a separate Madhūka monograph (*Madhuca indica*), so an answer about Madhūka can get a Yashtimadhu Safety Note.

## Demo

```bash
# Full cited answer (requires API keys + credits)
python scripts/demo_query.py --question "Which classical formulations are indicated for Amavata?"

# Retrieval and context only: no LLM calls (a few Cohere calls)
python scripts/dry_run_query.py
```

Returns a structured, cited answer: classical formulations with ingredient tables, doses, and anupāna, each claim tagged `【N】` and traceable to a source document and page.

<!-- Add a terminal screenshot here, e.g.:  ![AyurKosha demo](docs/screenshots/demo_amavata.png) -->

## Tech Stack

- **Python** + **FastAPI**: API layer
- **Claude (Anthropic)**: query expansion and answer generation
- **Cohere**: multilingual embeddings and cross-encoder reranking
- **Pinecone**: vector search
- **BM25 (rank_bm25)**: keyword search with a custom Ayurvedic tokenizer
- **Redis**: query caching (planned)

## Quick Start

```bash
# 1. Clone and setup
git clone https://github.com/logn1602/ayurkosha.git
cd ayurkosha
make setup

# 2. Add your API keys to .env

# 3. Add documents to data/raw/ subdirectories

# 4. Build synonym dictionary
make synonyms

# 5. Run ingestion
make ingest

# 6. Start the server
make serve

# 7. Query
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Which classical formulations are indicated for Amavata?"}'
```

## Project Structure

```
ayurkosha/
├── config/          # Settings and logging
├── data/            # Raw docs, synonyms, eval datasets, cache
├── src/
│   ├── ingestion/   # Document loading, chunking, embedding, indexing
│   ├── query/       # Query expansion, HyDE, step-back, filter inference
│   ├── retrieval/   # Semantic search, BM25, RRF fusion
│   ├── reranking/   # Cohere rerank, MMR diversity filtering
│   ├── context/     # Parent expansion, reordering, compression
│   ├── generation/  # Claude prompts, generation, citation verification
│   ├── evaluation/  # Retrieval metrics, generation metrics, LLM judge
│   └── utils/       # Caching, feedback, transliteration
├── api/             # FastAPI endpoints
├── scripts/         # CLI tools for ingestion, evaluation, data prep
└── tests/           # Unit and integration tests
```

## License

MIT
