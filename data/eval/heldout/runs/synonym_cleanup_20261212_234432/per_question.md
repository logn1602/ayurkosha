Labels: data/eval/heldout/eval_heldout.json (sha256 45cfb9880941)

eval_20261212_234439_rrf.jsonl  [rrf, index ayurkosha-v2, 2026-12-12T23:44:38, same labels]
  work:    Hit@6 1.0  Recall@6 0.8583  MRR@6 0.9167  MRR@15 0.9167
  passage: Hit@6 0.85  Recall@6 0.5272  MRR@6 0.6625  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8583, 'precision_at_k': 0.75, 'mrr': 0.9167, 'mrr_at_k': 0.9167, 'hit_rate': 1.0}
eval_20261212_235517_rrf.jsonl  [rrf, index ayurkosha-v2, 2026-12-12T23:55:16, same labels]
  work:    Hit@6 1.0  Recall@6 0.8583  MRR@6 0.8917  MRR@15 0.8917
  passage: Hit@6 0.85  Recall@6 0.5272  MRR@6 0.6375  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8583, 'precision_at_k': 0.75, 'mrr': 0.8917, 'mrr_at_k': 0.8917, 'hit_rate': 1.0}
eval_20261213_022826_rrf.jsonl  [rrf, index ayurkosha-v2, 2026-12-13T02:28:26, same labels]
  work:    Hit@6 1.0  Recall@6 0.8583  MRR@6 0.8917  MRR@15 0.8917
  passage: Hit@6 0.85  Recall@6 0.5272  MRR@6 0.6375  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8583, 'precision_at_k': 0.75, 'mrr': 0.8917, 'mrr_at_k': 0.8917, 'hit_rate': 1.0}

| config | Hit@6 work | Recall@6 work | MRR@6 work | Hit@6 passage | Recall@6 passage | MRR@6 passage | MRR@15 work |
|---|---|---|---|---|---|---|---|
| rrf@12-12T23:44 | 1.000 | 0.858 | 0.917 | 0.850 | 0.527 | 0.662 | 0.917 |
| rrf@12-12T23:55 | 1.000 | 0.858 | 0.892 | 0.850 | 0.527 | 0.637 | 0.892 |
| rrf@12-13T02:28 | 1.000 | 0.858 | 0.892 | 0.850 | 0.527 | 0.637 | 0.892 |

**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict bound): a chunk counts only if its parent is a supporting passage, or it is within ±1 page of one in the same source file; passage Recall@6 is the share of supporting passages covered, capped at 6/(set size) for large sets. MRR@6 is the headline MRR at both levels (first hit within the top 6). MRR@15 uses the whole 15-deep scored list; n/a for rerank_mmr, whose list is only 6 long.

Work level: rank of the first gold-work chunk

| id | gold | rrf@12-12T23:44 | rrf@12-12T23:55 | rrf@12-13T02:28 |
|---|---|---|---|---|
| eval_101 | api | 1 | 1 | 1 |
| eval_102 | api, ashtanga_hridaya, sushruta | 1 | 1 | 1 |
| eval_103 | api | 1 | 2 | 2 |
| eval_104 | api, ashtanga_hridaya | 1 | 1 | 1 |
| eval_105 | api | 1 | 1 | 1 |
| eval_106 | afi | 3 | 3 | 3 |
| eval_107 | afi | 1 | 1 | 1 |
| eval_108 | afi | 1 | 1 | 1 |
| eval_109 | afi | 1 | 1 | 1 |
| eval_110 | afi | 1 | 1 | 1 |
| eval_111 | sushruta | 1 | 1 | 1 |
| eval_112 | sushruta | 2 | 2 | 2 |
| eval_113 | sushruta, afi | 1 | 1 | 1 |
| eval_114 | sushruta, afi | 2 | 2 | 2 |
| eval_115 | sushruta, afi | 1 | 1 | 1 |
| eval_116 | ashtanga_hridaya, sushruta | 1 | 1 | 1 |
| eval_117 | sushruta | 1 | 1 | 1 |
| eval_118 | ashtanga_hridaya, sushruta | 1 | 1 | 1 |
| eval_119 | ashtanga_hridaya, sushruta | 1 | 1 | 1 |
| eval_120 | ashtanga_hridaya, sushruta | 1 | 1 | 1 |

Cells: rank of the first gold-work chunk in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.

Passage level: rank of the first chunk on a supporting passage

| id | gold | rrf@12-12T23:44 | rrf@12-12T23:55 | rrf@12-13T02:28 |
|---|---|---|---|---|
| eval_101 | 2 passages | - | - | - |
| eval_102 | 7 passages | 4 | 4 | 4 |
| eval_103 | 2 passages | 1 | 2 | 2 |
| eval_104 | 4 passages | 1 | 1 | 1 |
| eval_105 | 1 passages | 1 | 1 | 1 |
| eval_106 | 1 passages | - | - | - |
| eval_107 | 3 passages | 1 | 1 | 1 |
| eval_108 | 2 passages | 1 | 1 | 1 |
| eval_109 | 3 passages | 1 | 1 | 1 |
| eval_110 | 1 passages | 7 | 7 | 7 |
| eval_111 | 14 passages | 1 | 1 | 1 |
| eval_112 | 12 passages | 4 | 4 | 4 |
| eval_113 | 10 passages | 2 | 2 | 2 |
| eval_114 | 7 passages | 2 | 2 | 2 |
| eval_115 | 9 passages | 4 | 4 | 4 |
| eval_116 | 28 passages | 1 | 1 | 1 |
| eval_117 | 8 passages | 1 | 1 | 1 |
| eval_118 | 30 passages | 1 | 1 | 1 |
| eval_119 | 32 passages | 2 | 2 | 2 |
| eval_120 | 24 passages | 1 | 1 | 1 |

Cells: rank of the first chunk hitting a supporting passage (parent id, or ±1 page in the same file) in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.
