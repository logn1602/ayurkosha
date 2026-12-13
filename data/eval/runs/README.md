# Saved comparison runs

One folder per comparison phase, written by `scripts/run_comparison.py --phase <before|after> --run`:

| File | What it holds |
|---|---|
| `eval_<ts>_<config>.json` | the run's per-question metrics and summary |
| `eval_<ts>_<config>.jsonl` | the **retrieval trace**: a run header (config, `retrievers` (the legs fused, e.g. `["semantic", "bm25"]`), index, the query settings, what the stores hold as read from the data: source files, how the BM25 store was built, Pinecone vector count; retrieval params, labels file + sha256, timestamp, `rerank_skipped_questions` (each question scored on the unranked list, with the reason: cap hit, timeout, rate limited or API error; the requests sent; the error), `rerank_skips_resolved` (earlier skips a resume fixed, with when), summary), then one line per question with the ranked candidates at each stage (`fused`, `rerank`, `mmr`): chunk id, work, source, page, stage score, and `rerank_skip` when it skipped |
| `eval_<ts>_<config>.log` | the **run log** (runs from 2026-12-10 on): every warning from any library, every retry, every skipped rerank, retries that later succeeded, one line per Cohere rerank and embed request and per question, and the rerank requests sent; a resume appends to it. Every line is redacted before it is written (`src/utils/redact.py`): the configured Cohere, Pinecone and LLM API keys, anything shaped like one, and auth header or key field values become `[REDACTED]`, and the home folder becomes `~`. Error text saved in the results and trace is redacted the same way |
| `per_question.md` | summary table with Hit@6, Recall@6, **MRR@6** at **work level** (lenient: any chunk of a gold work) and **passage level** (strict: a chunk on one of the row's `gold_passages`, or ±1 page of one in the same file; no ±1 for the Formulary), plus work-level MRR@15 (n/a for rerank_mmr); then the rank of the first hit per question and config at each level, with `+`/`-`/`=` where rerank helps or hurts |
| `comparison.json` | the phase's summaries (rescored against the labels at run time) |

The results and trace are written as the run goes, one question at a time. If a phase stops (Cohere quota, Claude credits or billing, network, Ctrl-C),
`python scripts/run_comparison.py --phase <phase> --resume` shows what is left and what it will cost, and
adding `--run` continues it in the same folder: finished runs are kept and a stopped run picks up at its
next question. Only VALID runs go into `per_question.md` and `comparison.json`.

Headers written before 2026-12-10 had no `retrievers` field. It was backfilled into every
committed trace with `scripts/backfill_retrievers.py`, from the trace itself: each fused
candidate records which retrievers returned it, so a leg that never shows up was never called.
Those headers also carry `"retrievers_backfilled": "2026-12-10"`. Only line 1 of each trace
changed, and rescoring every folder gives the same tables as before. Older runs have no log file
and no skip records; none of the committed runs has a skipped question left.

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

## Synonym cleanup

`synonym_cleanup_20261212_234432` checks the 2026-12-12 herb synonym edit with rrf (no
Cohere or LLM calls; queries cached). Thirteen generic words were removed from the herb
synonym file (Tikta, Agni, Arishta, Sthira and others; Vishwa from Ativisha only), and
the BM25 index was rebuilt offline. A synonym edit is meant to leave retrieval as it was,
but BM25 adds each chunk's synonyms at index time, so 2,205 chunks got different tokens and
scores shifted for every query.

- `before`: the live index before the edit.
- `after_krishna_removed`: a first version that also removed Krishna from Pippali and
  Maricha. eval_003 (Pippali) slipped from passage rank 1 to 2 and passage MRR@6 fell
  from 0.647 to 0.632. The Pharmacopoeia lists Kṛṣṇā under both plants, so it went back.
- `after`: the version merged. Krishna stays for BM25 but doesn't start a safety lookup.

Final result on this set: passage MRR@6 0.647 to 0.648, Hit@6 unchanged (work 1.0,
passage 0.90). eval_024 rises (work 3 to 2, passage 5 to 4). eval_029 keeps rank 1 but
covers 5 of its 33 supporting passages in the top 6 instead of 6. 15 of the 50 questions
across both sets have a different top 6, mostly order swaps. The held-out result and the
decision are in `../heldout/runs/README.md`. `per_question.md` has all three runs.

## Rerank recheck

`rerank_recheck_20261213_145005` reruns the scored pipelines after the synonym cleanup and
its BM25 rebuild: rerank (30 reranks, queries cached, no retries), plus `bm25_only` and
`semantic_only` (rrf with one leg left out, no Cohere or LLM calls). Building an embed or
LLM client was blocked in every run. Its `per_question.md` also has the 2026-12-10
single-retriever runs and `recheck_20261210_194919`'s rerank.

Rerank is unchanged: passage MRR@6 0.729, Hit@6 0.967, the same first-hit rank for every
question (eval_023 still at 11). The rerank pool changed, so eval_003 and eval_009 have a
reordered top 6 with the same first hit. Semantic only is unchanged. BM25 only keeps MRR@6
0.380 and Hit@6 0.633; passage Recall@6 goes from 0.306 to 0.289. The held-out runs are in
`../heldout/runs/rerank_recheck_20261213_145005/`.
