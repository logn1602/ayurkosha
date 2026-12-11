# Evaluation

How AyurKosha's retrieval is measured, how to run it, and where every number comes from.
The headline results are in the top-level README.

## Question sets

- **Main set**: 30 questions (`data/eval/eval_dataset.json`) across pharmacopoeia, formulation,
  clinical and classical categories, with gold sources found in the corpus. Retrieval was tuned on it.
- **Held-out set**: 20 questions (`data/eval/heldout/`), kept out of all tuning. The final pipeline was
  run on it once, at the end.

How gold sources are chosen, and the dated rules behind them: `data/eval/LABELING_CRITERIA.md`.

## Metrics

All scores are at k = 6, the number of passages the model sees.

- **Work level** counts a hit when any chunk from a gold work is in the top 6.
- **Passage level** counts a hit only for a chunk on a supporting passage, or within one page of it in the
  same file. For clinical and classical questions on Sushruta and Ashtanga Hridaya, the cited chapter
  counts.
- **Hit@6**: share of questions with a hit in the top 6. **MRR@6**: mean of 1 / rank of the first hit
  (0 if none in the top 6). **Recall@6**: share of supporting passages covered, capped at 6 / (set size).

With 20 held-out questions, one question moves Hit@6 by 0.05.

## Results and run folders

- Main-set comparison runs: `data/eval/runs/README.md`.
- Held-out runs, every pipeline on both setups, the single-retriever baselines and the
  semantic + rerank test (main set passed, held-out did not confirm it, so BM25 stays):
  `data/eval/heldout/runs/README.md`.
- Each run folder has a `per_question.md` with the rank of the first hit for every question.

The answer-quality judge scores were taken against the old index and are not reported until they are re-run.

## Commands

```bash
make eval-retrieval                   # retrieval metrics: Cohere + Pinecone, no LLM calls (30 rerank calls)
python scripts/run_eval.py --judge    # adds LLM-judge answer scores (LLM credits)
python scripts/run_eval.py --resume data/eval/eval_results/<run>.json   # continue a stopped run
python scripts/run_eval.py --retrieval-only --retrievers semantic --max-reranks 30   # one leg, capped reranks
python scripts/rescore.py data/eval/runs/<phase>_<ts>   # rescore saved runs offline, zero API calls
python scripts/rescore.py data/eval/runs/<phase>_<ts> --per-question --labels path/to/labels.json
```

## Robustness

Results are saved after every question, so a run stopped by a quota error, a network failure or Ctrl-C
keeps what it finished, and `--resume` runs only the rest. Pinecone queries and Cohere reranks retry
transient network errors with backoff. An exhausted Cohere monthly quota stops the run at once, and so
does an LLM credit, billing or API key error (in generation, the judge or HyDE), so no reranks are spent
after it. `--max-reranks N` caps the rerank requests a run may send, retries included.

Each run header records what the stores actually hold, read from the data rather than from settings, and
a resume refuses to continue on stores that changed. It also records the retrievers fused and every
question that skipped rerank, with the reason (cap hit, timeout, rate limited, API error).

A log file beside each run keeps every warning, retry and skipped call, including retries that later
succeeded, and one line per Cohere request. API keys and auth header values are redacted from the log and
from any error text a run saves.
