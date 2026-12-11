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

AyurKosha ships with a **30-question evaluation harness** (`scripts/run_eval.py`) spanning pharmacopoeia, formulation, clinical, and classical categories, with gold sources grounded in the actual corpus. A separate **20-question held-out set** (`data/eval/heldout/`) was kept out of all tuning; the final pipeline was run on it once, at the end. Retrieval metrics make no LLM calls; an optional Claude LLM-judge scores answer quality.

**Retrieval quality**: does the correct source reach the model's context? The current pipeline (semantic search and BM25 fused with RRF, then Cohere rerank, top 6), scored on 2026-12-10 against the final labels:

| Set | Work Hit@6 | Work MRR@6 | Passage Hit@6 | Passage MRR@6 | Passage Recall@6 |
|---|---|---|---|---|---|
| Main (30 questions, tuned on) | 0.967 | 0.839 | 0.967 | 0.729 | 0.551 |
| Held out (20 questions, never tuned on) | 1.000 | 0.883 | 0.950 | 0.796 | 0.642 |

Work level counts any chunk from a gold work. Passage level counts only a chunk on a supporting passage
(±1 page); for clinical and classical questions on Sushruta and Ashtanga Hridaya the cited chapter counts
(rule and date in `data/eval/LABELING_CRITERIA.md`). On the held-out set one question moves Hit@6 by 0.05.

**Ablation** (passage level, same labels in every row):

| Retrieval | Main MRR@6 | Main Hit@6 | Main Recall@6 | Held-out MRR@6 | Held-out Hit@6 | Held-out Recall@6 |
|---|---|---|---|---|---|---|
| BM25 only | 0.380 | 0.633 | 0.306 | 0.272 | 0.600 | 0.264 |
| Semantic only | **0.775** | 0.867 | 0.480 | 0.762 | 0.850 | 0.518 |
| Hybrid (RRF) | 0.647 | 0.900 | 0.503 | 0.662 | 0.850 | 0.527 |
| Semantic + rerank (top 100) | 0.748 | **0.967** | **0.569** | 0.725 | **0.950** | **0.654** |
| Hybrid + rerank (current) | 0.729 | **0.967** | 0.551 | **0.796** | **0.950** | 0.642 |
| Hybrid (RRF), old setup | 0.343 | 0.700 | 0.333 | 0.362 | 0.600 | 0.216 |
| Hybrid + rerank, old setup | 0.555 | 0.767 | 0.370 | 0.646 | 0.800 | 0.418 |

The old setup is the index and stores from before the corpus work: the three unreadable volumes still
indexed, and none of the text fixes (font-map decoding, diacritic folding, glued-word splitting, context
headers, header items in BM25).

- **Semantic search does most of the work.** Alone it has the best MRR@6 of the lists without rerank on
  both sets, and on the main set it is above the full pipeline (0.775 vs 0.729).
- **Fusing in BM25 lowers MRR@6.** RRF moves down 10 of the 21 main questions and 5 of the 14 held-out
  questions that semantic search alone answers at rank 1, mostly to rank 2 or 3. Hit@6 stays about the same.
- **The reranker earns its place on Hit@6.** It scores the whole fused list (50 chunks from each leg), and
  brings seven questions into the top 6 that semantic search alone misses, while losing two (the weak spots
  below).
- **Reranking semantic search alone** (its top 100, the same pool size as the hybrid's 50 + 50) passes on
  the main set (MRR@6 0.748 vs 0.729, Hit@6 equal at 0.967) but is lower on the held-out set (MRR@6 0.725
  vs 0.796). The rule, fixed before the run: drop BM25 only if the main set passes and the held-out set
  confirms it. Held-out did not confirm it, so the pipeline is unchanged.
- **BM25 stays.** Semantic search does most of the work, and BM25 stays because it catches exact-term
  questions like eval_101 ("What are the Ayurvedic properties of liquorice root (Mulethi)?"). Its monograph
  is not in semantic search's top 100 at all. BM25 finds it at rank 16, because the monograph lists the
  herb's names "liquorice root" and "mulethi", and the hybrid pipeline then answers it at rank 1.
- **The corpus work is the largest gain:** with rerank, passage MRR@6 0.555 to 0.729 on the main set and
  0.646 to 0.796 held out.

Runs, how each was made and per-question ranks: `data/eval/runs/` and `data/eval/heldout/runs/README.md`.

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

**Answer quality**: Claude LLM-as-judge, 0 to 10, across 30 questions:

| Metric | Score |
|---|---|
| Faithfulness | **7.6 / 10** |
| Relevance | **8.5 / 10** |
| Completeness | **7.5 / 10** |
| Citation accuracy | **100%** (0 hallucinated citations) |
| Safety disclaimer present | **100%** |

> *Answer-quality figures are pending re-evaluation: these judge scores came from runs against the old index.*

```bash
make eval-retrieval                   # retrieval metrics (Cohere + Pinecone; no Claude cost)
python scripts/run_eval.py --judge    # adds LLM-judge answer scores
python scripts/run_eval.py --resume data/eval/eval_results/<run>.json   # continue a stopped run
python scripts/run_eval.py --retrieval-only --retrievers semantic --max-reranks 30   # one leg, capped reranks
python scripts/rescore.py data/eval/runs/<phase>_<ts>   # rescore saved runs offline, zero API calls
```

Results are saved after every question, so a run stopped by a quota error, a network failure or Ctrl-C keeps
what it finished, and `--resume` runs only the rest. Pinecone queries and Cohere reranks retry transient
network errors with backoff. An exhausted Cohere monthly quota stops the run at once, and so does a Claude
credit, billing or API key error (in generation, the judge or HyDE), so no reranks are spent after it.
Each run header records what the stores actually hold, read from the data rather than from settings, and a
resume refuses to continue on stores that changed. It also records the retrievers fused and every question
that skipped rerank, with the reason (cap hit, timeout, rate limited, API error). A log file beside each run
keeps every warning, retry and skipped call, including retries that later succeeded, and one line per Cohere
request. API keys and auth header values are redacted from the log and from any error text a run saves. `--max-reranks N` caps the rerank requests a run may send, retries included.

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
