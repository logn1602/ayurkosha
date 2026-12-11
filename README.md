# AyurKosha

**The Ayurvedic Knowledge Treasury** — A hybrid search RAG system with verified citations over classical Ayurvedic texts, pharmacopoeia, research literature, and clinical guidelines.

## What It Does

Ask any Ayurvedic question → get a direct, cited answer traceable to the exact source text, chapter, and verse. Every claim is verified. Every formulation includes safety information.

## Architecture

```
Query → Expansion → Semantic + BM25 → RRF Fusion → Cohere Rerank → MMR → Context Assembly → Claude → Citation Verify → Answer
```

**6 RAG patterns implemented** (Graph, Adaptive planned): Hybrid Search, RAG-Fusion, Reranking, Query Transformation, Parent-Child Retrieval, Self-Corrective.

## Corpus

| Work | Edition (source files) | Status |
|---|---|---|
| Sushruta Samhita | Bhishagratna English translation, vols 1–3 | indexed |
| Ayurvedic Pharmacopoeia of India (API) | official monographs | indexed |
| Ayurvedic Formulary of India (AFI) | parts 1–2 | indexed |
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

AyurKosha ships with a **30-question evaluation harness** (`scripts/run_eval.py`) spanning pharmacopoeia, formulation, clinical, and classical categories, with gold sources grounded in the actual corpus. Retrieval metrics run fully offline (no LLM cost); an optional Claude LLM-judge scores answer quality.

**Retrieval quality** — does the correct source reach the model's context?

> *Retrieval figures are pending re-evaluation: an audit found gold-label and corpus-text issues (OCR/font-encoding noise) that affect them.*

**Known weak spots.** Both are reranker misses: the labels are right, and each is left as is and counts as a miss.
- **eval_023** ("How is Kasa (cough) treated in Ayurveda?"). The reranker puts the Ashtanga Hridaya glossary
  entry for Kasa ("Sudden, noisy expulsion of air from the lungs... may be suppressed by soothing liquids or
  drugs") first, and the Sushruta chapter on Kasa (Uttaratantra 52) at rank 11, outside the top 6. Before
  reranking (rrf) that chapter is at rank 3. The reranker prefers a short definition to the treatment chapter.
- **eval_120** (held out: "In the seasonal regimen, in which season should the doshas that built up during
  each earlier season be subdued or pacified?"). The gold passages are at rank 1 under rrf, but the reranker
  moves general dosha-subduing treatment text above them and the first gold passage (Ashtanga Hridaya p94, on
  the time to eliminate each dosha) falls to rank 8. The setup from before this work shows the same miss
  (rank 9), so it is the reranker, not a recent change. Found on the one held-out run; nothing was tuned on it.

**Answer quality** — Claude LLM-as-judge, 0–10, across 30 questions:

| Metric | Score |
|---|---|
| Faithfulness | **7.6 / 10** |
| Relevance | **8.5 / 10** |
| Completeness | **7.5 / 10** |
| Citation accuracy | **100%** — 0 hallucinated citations |
| Safety disclaimer present | **100%** |

> *Answer-quality figures are pending re-evaluation: these judge scores came from runs against the old index.*

```bash
make eval-retrieval                   # retrieval metrics (Cohere + Pinecone; no Claude cost)
python scripts/run_eval.py --judge    # adds LLM-judge answer scores
python scripts/run_eval.py --resume data/eval/eval_results/<run>.json   # continue a stopped run
python scripts/rescore.py data/eval/runs/<phase>_<ts>   # rescore saved runs offline, zero API calls
```

Results are saved after every question, so a run stopped by a quota error, a network failure or Ctrl-C keeps
what it finished, and `--resume` runs only the rest. Pinecone queries and Cohere reranks retry transient
network errors with backoff. An exhausted Cohere monthly quota stops the run at once, and so does a Claude
credit, billing or API key error (in generation, the judge or HyDE), so no reranks are spent after it.
Each run header records what the stores actually hold, read from the data rather than from settings, and a
resume refuses to continue on stores that changed.

## Grounding & Safety

Every factual claim is checked against the retrieved sources: **citations that don't map to a real source are stripped and reported**, and the system **declines to answer beyond its sources** rather than hallucinate.

> **Q:** What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha?
> **A:** *"…the provided source passages do not contain information about Ashwagandha… I am unable to provide these properties, as doing so would require generating information not present in the provided texts."*

Rasa Shastra (mineral/metallic) preparations always trigger a supervision warning, and clinical answers close with a qualified-practitioner (Vaidya) disclaimer.

## Demo

```bash
# Full cited answer (requires API keys + credits)
python scripts/demo_query.py --question "Which classical formulations are indicated for Amavata?"

# Retrieval + context assembly only — zero API cost
python scripts/dry_run_query.py
```

Returns a structured, cited answer — classical formulations with ingredient tables, doses, and anupāna — each claim tagged `【N】` and traceable to a source document and page.

<!-- Add a terminal screenshot here, e.g.:  ![AyurKosha demo](docs/screenshots/demo_amavata.png) -->

## Tech Stack

- **Python** + **FastAPI** — API layer
- **Claude (Anthropic)** — Query expansion + answer generation
- **Cohere** — Multilingual embeddings + cross-encoder reranking
- **Pinecone** — Vector search
- **BM25 (rank_bm25)** — Keyword search with custom Ayurvedic tokenizer
- **Redis** — Query caching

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
