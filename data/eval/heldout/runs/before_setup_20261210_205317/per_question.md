Labels: data/eval/heldout/eval_heldout.json (sha256 45cfb9880941)

eval_20261210_205318_rrf.jsonl  [rrf, index ayurkosha, 2026-12-10T20:53:17, same labels]
  work:    Hit@6 0.85  Recall@6 0.7167  MRR@6 0.7667  MRR@15 0.781
  passage: Hit@6 0.6  Recall@6 0.216  MRR@6 0.3617  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.7167, 'precision_at_k': 0.6167, 'mrr': 0.781, 'mrr_at_k': 0.7667, 'hit_rate': 0.85}
eval_20261210_205803_rerank.jsonl  [rerank, index ayurkosha, 2026-12-10T20:58:02, same labels]
  work:    Hit@6 0.9  Recall@6 0.7833  MRR@6 0.75  MRR@15 0.7545
  passage: Hit@6 0.8  Recall@6 0.4181  MRR@6 0.6458  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.7833, 'precision_at_k': 0.6167, 'mrr': 0.7545, 'mrr_at_k': 0.75, 'hit_rate': 0.9}

| config | Hit@6 work | Recall@6 work | MRR@6 work | Hit@6 passage | Recall@6 passage | MRR@6 passage | MRR@15 work |
|---|---|---|---|---|---|---|---|
| rrf@12-10T20:53 | 0.850 | 0.717 | 0.767 | 0.600 | 0.216 | 0.362 | 0.781 |
| rerank@12-10T20:58 | 0.900 | 0.783 | 0.750 | 0.800 | 0.418 | 0.646 | 0.754 |

**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict bound): a chunk counts only if its parent is a supporting passage, or it is within ±1 page of one in the same source file; passage Recall@6 is the share of supporting passages covered, capped at 6/(set size) for large sets. MRR@6 is the headline MRR at both levels (first hit within the top 6). MRR@15 uses the whole 15-deep scored list; n/a for rerank_mmr, whose list is only 6 long.

Work level: rank of the first gold-work chunk

| id | gold | rrf@12-10T20:53 | rerank@12-10T20:58 |
|---|---|---|---|
| eval_101 | api | 1 | 1 |
| eval_102 | api, ashtanga_hridaya, sushruta | 1 | 1 |
| eval_103 | api | - | 6 |
| eval_104 | api, ashtanga_hridaya | 1 | 1 |
| eval_105 | api | 2 | 2 |
| eval_106 | afi | 7 | - |
| eval_107 | afi | 1 | 1 |
| eval_108 | afi | 1 | 2 |
| eval_109 | afi | 7 | 11 |
| eval_110 | afi | 1 | 3 |
| eval_111 | sushruta | 1 | 1 |
| eval_112 | sushruta | 3 | 1 |
| eval_113 | sushruta, afi | 1 | 1 |
| eval_114 | sushruta, afi | 1 | 1 |
| eval_115 | sushruta, afi | 2 | 1 |
| eval_116 | ashtanga_hridaya, sushruta | 1 | 1 |
| eval_117 | sushruta | 1 | 2 |
| eval_118 | ashtanga_hridaya, sushruta | 1 | 1 |
| eval_119 | ashtanga_hridaya, sushruta | 1 | 1 |
| eval_120 | ashtanga_hridaya, sushruta | 1 | 1 |

Cells: rank of the first gold-work chunk in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.

Passage level: rank of the first chunk on a supporting passage

| id | gold | rrf@12-10T20:53 | rerank@12-10T20:58 |
|---|---|---|---|
| eval_101 | 2 passages | - | 1 |
| eval_102 | 7 passages | 4 | 1 |
| eval_103 | 2 passages | - | 9 |
| eval_104 | 4 passages | 3 | 1 |
| eval_105 | 1 passages | 2 | 4 |
| eval_106 | 1 passages | - | - |
| eval_107 | 3 passages | - | 1 |
| eval_108 | 2 passages | - | 2 |
| eval_109 | 3 passages | - | - |
| eval_110 | 1 passages | 15 | 3 |
| eval_111 | 14 passages | 1 | 1 |
| eval_112 | 12 passages | 4 | 2 |
| eval_113 | 10 passages | 5 | 1 |
| eval_114 | 7 passages | 1 | 1 |
| eval_115 | 9 passages | 10 | 1 |
| eval_116 | 28 passages | 2 | 1 |
| eval_117 | 8 passages | 5 | 3 |
| eval_118 | 30 passages | 1 | 1 |
| eval_119 | 32 passages | 1 | 1 |
| eval_120 | 24 passages | 1 | 9 |

Cells: rank of the first chunk hitting a supporting passage (parent id, or ±1 page in the same file) in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.
