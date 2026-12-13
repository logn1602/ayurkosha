Labels: data/eval/heldout/eval_heldout.json (sha256 45cfb9880941)

eval_20261210_211229_semantic_only.jsonl  [semantic_only, index ayurkosha-v2, 2026-12-10T21:12:28, same labels]
  work:    Hit@6 1.0  Recall@6 0.8667  MRR@6 0.95  MRR@15 0.95
  passage: Hit@6 0.85  Recall@6 0.5182  MRR@6 0.7625  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8667, 'precision_at_k': 0.775, 'mrr': 0.95, 'mrr_at_k': 0.95, 'hit_rate': 1.0}
eval_20261210_211235_bm25_only.jsonl  [bm25_only, index ayurkosha-v2, 2026-12-10T21:12:35, same labels]
  work:    Hit@6 0.9  Recall@6 0.7667  MRR@6 0.8083  MRR@15 0.8155
  passage: Hit@6 0.6  Recall@6 0.2639  MRR@6 0.2717  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.7667, 'precision_at_k': 0.65, 'mrr': 0.8155, 'mrr_at_k': 0.8083, 'hit_rate': 0.9}
eval_20261210_204752_rerank.jsonl  [rerank, index ayurkosha-v2, 2026-12-10T20:47:51, same labels]
  work:    Hit@6 1.0  Recall@6 0.8583  MRR@6 0.8833  MRR@15 0.8833
  passage: Hit@6 0.95  Recall@6 0.642  MRR@6 0.7958  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8583, 'precision_at_k': 0.725, 'mrr': 0.8833, 'mrr_at_k': 0.8833, 'hit_rate': 1.0}
eval_20261213_145034_bm25_only.jsonl  [bm25_only, index ayurkosha-v2, 2026-12-13T14:50:33, same labels]
  work:    Hit@6 0.9  Recall@6 0.7833  MRR@6 0.8083  MRR@15 0.8155
  passage: Hit@6 0.65  Recall@6 0.2781  MRR@6 0.2833  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.7833, 'precision_at_k': 0.65, 'mrr': 0.8155, 'mrr_at_k': 0.8083, 'hit_rate': 0.9}
eval_20261213_145039_semantic_only.jsonl  [semantic_only, index ayurkosha-v2, 2026-12-13T14:50:39, same labels]
  work:    Hit@6 1.0  Recall@6 0.8667  MRR@6 0.95  MRR@15 0.95
  passage: Hit@6 0.85  Recall@6 0.5182  MRR@6 0.7625  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8667, 'precision_at_k': 0.775, 'mrr': 0.95, 'mrr_at_k': 0.95, 'hit_rate': 1.0}
eval_20261213_145602_rerank.jsonl  [rerank, index ayurkosha-v2, 2026-12-13T14:56:01, same labels]
  work:    Hit@6 1.0  Recall@6 0.8583  MRR@6 0.8833  MRR@15 0.8833
  passage: Hit@6 0.95  Recall@6 0.642  MRR@6 0.7958  (20 questions with supporting passages)
  as run:  {'recall_at_k': 0.8583, 'precision_at_k': 0.725, 'mrr': 0.8833, 'mrr_at_k': 0.8833, 'hit_rate': 1.0}

| config | Hit@6 work | Recall@6 work | MRR@6 work | Hit@6 passage | Recall@6 passage | MRR@6 passage | MRR@15 work |
|---|---|---|---|---|---|---|---|
| semantic_only@12-10T21:12 | 1.000 | 0.867 | 0.950 | 0.850 | 0.518 | 0.762 | 0.950 |
| bm25_only@12-10T21:12 | 0.900 | 0.767 | 0.808 | 0.600 | 0.264 | 0.272 | 0.816 |
| rerank@12-10T20:47 | 1.000 | 0.858 | 0.883 | 0.950 | 0.642 | 0.796 | 0.883 |
| bm25_only@12-13T14:50 | 0.900 | 0.783 | 0.808 | 0.650 | 0.278 | 0.283 | 0.816 |
| semantic_only@12-13T14:50 | 1.000 | 0.867 | 0.950 | 0.850 | 0.518 | 0.762 | 0.950 |
| rerank@12-13T14:56 | 1.000 | 0.858 | 0.883 | 0.950 | 0.642 | 0.796 | 0.883 |

**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict bound): a chunk counts only if its parent is a supporting passage, or it is within ±1 page of one in the same source file; passage Recall@6 is the share of supporting passages covered, capped at 6/(set size) for large sets. MRR@6 is the headline MRR at both levels (first hit within the top 6). MRR@15 uses the whole 15-deep scored list; n/a for rerank_mmr, whose list is only 6 long.

Work level: rank of the first gold-work chunk

| id | gold | semantic_only@12-10T21:12 | bm25_only@12-10T21:12 | rerank@12-10T20:47 | bm25_only@12-13T14:50 | semantic_only@12-13T14:50 | rerank@12-13T14:56 |
|---|---|---|---|---|---|---|---|
| eval_101 | api | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_102 | api, ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_103 | api | 1 | 7 | 2 | 7 | 1 | 2 |
| eval_104 | api, ashtanga_hridaya | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_105 | api | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_106 | afi | 2 | 1 | 3 | 1 | 2 | 3 |
| eval_107 | afi | 1 | 3 | 1 | 3 | 1 | 1 |
| eval_108 | afi | 1 | 1 | 2 | 1 | 1 | 2 |
| eval_109 | afi | 1 | - | 1 | - | 1 | 1 |
| eval_110 | afi | 2 | 2 | 3 | 2 | 2 | 3 |
| eval_111 | sushruta | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_112 | sushruta | 1 | 3 | 1 | 3 | 1 | 1 |
| eval_113 | sushruta, afi | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_114 | sushruta, afi | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_115 | sushruta, afi | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_116 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_117 | sushruta | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_118 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_119 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_120 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1 |

Cells: rank of the first gold-work chunk in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.

Passage level: rank of the first chunk on a supporting passage

| id | gold | semantic_only@12-10T21:12 | bm25_only@12-10T21:12 | rerank@12-10T20:47 | bm25_only@12-13T14:50 | semantic_only@12-13T14:50 | rerank@12-13T14:56 |
|---|---|---|---|---|---|---|---|
| eval_101 | 2 passages | - | - | 1 | - | - | 1 |
| eval_102 | 7 passages | 1 | 8 | 1 | 5 | 1 | 1 |
| eval_103 | 2 passages | 1 | 7 | 2 | 7 | 1 | 2 |
| eval_104 | 4 passages | 1 | 6 | 1 | 5 | 1 | 1 |
| eval_105 | 1 passages | 2 | 3 | 4 | 3 | 2 | 4 |
| eval_106 | 1 passages | 9 | - | 3 | - | 9 | 3 |
| eval_107 | 3 passages | 1 | 5 | 1 | 5 | 1 | 1 |
| eval_108 | 2 passages | 1 | 1 | 2 | 1 | 1 | 2 |
| eval_109 | 3 passages | 1 | - | 1 | - | 1 | 1 |
| eval_110 | 1 passages | 2 | - | 3 | - | 2 | 3 |
| eval_111 | 14 passages | 1 | 2 | 1 | 2 | 1 | 1 |
| eval_112 | 12 passages | 1 | 12 | 1 | 12 | 1 | 1 |
| eval_113 | 10 passages | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_114 | 7 passages | 1 | 1 | 1 | 1 | 1 | 1 |
| eval_115 | 9 passages | 7 | - | 1 | - | 7 | 1 |
| eval_116 | 28 passages | 1 | 6 | 1 | 6 | 1 | 1 |
| eval_117 | 8 passages | 1 | 3 | 1 | 3 | 1 | 1 |
| eval_118 | 30 passages | 1 | 3 | 1 | 3 | 1 | 1 |
| eval_119 | 32 passages | 1 | 5 | 1 | 5 | 1 | 1 |
| eval_120 | 24 passages | 4 | 5 | 8 | 5 | 4 | 8 |

Cells: rank of the first chunk hitting a supporting passage (parent id, or ±1 page in the same file) in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.
