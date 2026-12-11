# Saved comparison runs

One folder per comparison phase, written by `scripts/run_comparison.py --phase <before|after> --run`:

| File | What it holds |
|---|---|
| `eval_<ts>_<config>.json` | the run's per-question metrics and summary |
| `eval_<ts>_<config>.jsonl` | the **retrieval trace**: a run header (config, index, the query settings, what the stores hold as read from the data: source files, how the BM25 store was built, Pinecone vector count; retrieval params, labels file + sha256, timestamp, summary), then one line per question with the ranked candidates at each stage (`fused`, `rerank`, `mmr`): chunk id, work, source, page, stage score |
| `per_question.md` | summary table with Hit@6, Recall@6, **MRR@6** at **work level** (lenient: any chunk of a gold work) and **passage level** (strict: a chunk on one of the row's `gold_passages`, or ±1 page of one in the same file; no ±1 for the Formulary), plus work-level MRR@15 (n/a for rerank_mmr); then the rank of the first hit per question and config at each level, with `+`/`-`/`=` where rerank helps or hurts |
| `comparison.json` | the phase's summaries (rescored against the labels at run time) |

Both files are written as the run goes, one question at a time. If a phase stops (Cohere quota, Claude credits or billing, network, Ctrl-C),
`python scripts/run_comparison.py --phase <phase> --resume` shows what is left and what it will cost, and
adding `--run` continues it in the same folder: finished runs are kept and a stopped run picks up at its
next question. Only VALID runs go into `per_question.md` and `comparison.json`.

Commit each folder once its phase has finished (it then has `comparison.json`). The traces make a run independent of the index and stores it ran
on: `scripts/rescore.py` recomputes Hit@6, Recall@6 and MRR@6 at both levels, and MRR@15, against
any label file with zero API calls.

```bash
python scripts/rescore.py data/eval/runs/before_<ts> --per-question
python scripts/rescore.py data/eval/runs/before_<ts> --labels path/to/other_labels.json
```

## Single-retriever baselines

`single_retriever_20261210_211223` is not a comparison phase: it holds two rrf runs with one
leg left out, `semantic_only` and `bm25_only`, on the current index and stores. The left-out
retriever returns nothing, so RRF over the remaining list keeps its order, cut to the same 15.
They cost no Cohere or LLM calls (all 30 queries were in the embedding cache, and the run
refused to build either client). The same runner with both legs reproduced
`recheck_20261210_194919`'s rrf run exactly (30 of 30 fused lists). Its `per_question.md` also
has that recheck's rrf and rerank columns. The held-out set has the same two runs; results and
what they show are in `../heldout/runs/README.md`.

## Semantic + rerank baseline

`semantic_rerank_20261210_212743` is one rerank run with BM25 left out and semantic search
taken to its top 100, so the reranker gets a pool the size of the hybrid's 50 + 50 (30
reranks; queries cached). Its first pass left eval_030 unranked after the per-run cap of 30
attempts was used up, and it was resumed in place for eval_030 only (1 more rerank, which
succeeded); the other 29 questions are unchanged. Its `per_question.md` also has the
single-retriever runs and `recheck_20261210_194919`'s rrf and rerank. The rule fixed before
the run, the held-out run and the outcome (main set passes, held-out does not confirm, BM25
stays) are in `../heldout/runs/README.md`.
