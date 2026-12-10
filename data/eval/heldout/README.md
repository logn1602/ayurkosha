# Held-out eval set

`eval_heldout.json` holds 20 questions (eval_101 to eval_120): 5 each of pharmacopoeia,
formulation, clinical and classical. It uses the same schema and labeling criteria as
`../eval_dataset.json` (`../eval_dataset.schema.json`, `../LABELING_CRITERIA.md` v2).
None of its herbs, formulations, diseases or procedures appear in the main set.

**Nothing runs it by default.** `run_eval.py`, `run_comparison.py`, the Makefile targets
and the label build scripts all read `../eval_dataset.json` only. The set is kept for a
check after the improvements are tuned on the main 30, so it should be run once, at
the end. Tuning against it makes it one more dev set.

Status: proposed, not reviewed. Every row has
`method: "agent-proposed from corpus text, human-reviewed: pending"` and
`reviewed_by: null`. `source_commit` is the commit whose corpus and code the labels were
read from. The evidence for each row, and the works considered and rejected, are in
`heldout_review.md`.

Gold passages follow the main set's rules: page-level for the Pharmacopoeia, Ashtanga
Hridaya and the classical rows, whole monographs for the Formulary rows, and whole
Sushruta chapters for the clinical rows (with `gold_chapters`). On the clinical
treatment rows, the complete Formulary monograph sets are in `supporting_chunk_ids`
only (§2a).

To run it later (this costs API calls: one Cohere query embed per question the first
time, plus one rerank per question for any rerank pipeline):

```bash
python scripts/run_eval.py --dataset data/eval/heldout/eval_heldout.json \
    --retrieval-only --pipeline rerank --output data/eval/heldout/runs/
```
