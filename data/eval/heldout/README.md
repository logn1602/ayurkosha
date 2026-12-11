# Held-out eval set

`eval_heldout.json` holds 20 questions (eval_101 to eval_120): 5 each of pharmacopoeia,
formulation, clinical and classical. It uses the same schema and labeling criteria as
`../eval_dataset.json` (`../eval_dataset.schema.json`, `../LABELING_CRITERIA.md` v2).
None of its herbs, formulations, diseases or procedures appear in the main set.

**Nothing runs it by default.** `run_eval.py`, `run_comparison.py`, the Makefile targets
and the label build scripts read `../eval_dataset.json` only, except
`scripts/build_chapter_passages.py`, which writes chapter gold into both files. The set is kept for a
check after the improvements are tuned on the main 30, so it should be run once, at
the end. Tuning against it makes it one more dev set.

**Run once on 2026-12-10** with the final pipeline (rrf and rerank), and with the same two
pipelines on the setup from before this work. Two single-retriever baselines (semantic only,
BM25 only) were added the same day to measure each leg; they change nothing in the pipeline.
Results and how each run was made: `runs/README.md`. Any change tuned on these results would
make the set one more dev set.

Status: reviewed. The rows were proposed in 826f504 and confirmed by logn1602 on
2026-12-09, with the changes listed under "Review decisions" in `heldout_review.md`.
That file also has the evidence for each row and the works considered and rejected.

Gold passages follow the main set's rules: page-level for the Pharmacopoeia rows, whole
monographs for the Formulary rows, and whole chapters for every cited Sushruta or Ashtanga
Hridaya page on the clinical and classical rows (with `gold_chapters`; the classical rows
were page-level until the rule was extended on 2026-12-10). On the clinical treatment rows,
the complete Formulary monograph sets are in `supporting_chunk_ids` only (§2a).

To run it later (this costs API calls: one Cohere query embed per question the first
time, plus one rerank per question for any rerank pipeline):

```bash
python scripts/run_eval.py --dataset data/eval/heldout/eval_heldout.json \
    --retrieval-only --pipeline rerank --output data/eval/heldout/runs/
```
