Labels: data/eval/eval_dataset.json (sha256 487d8dcadf00)

eval_20261210_212744_semantic_rerank.jsonl  [semantic_rerank, index ayurkosha-v2, 2026-12-10T21:27:43, same labels]
  work:    Hit@6 0.9667  Recall@6 0.7833  MRR@6 0.8444  MRR@15 0.8467
  passage: Hit@6 0.9667  Recall@6 0.5687  MRR@6 0.7483  (30 questions with supporting passages)
  as run:  {'recall_at_k': 0.7833, 'precision_at_k': 0.7611, 'mrr': 0.8467, 'mrr_at_k': 0.8444, 'hit_rate': 0.9667}
eval_20261210_211224_semantic_only.jsonl  [semantic_only, index ayurkosha-v2, 2026-12-10T21:12:24, same labels]
  work:    Hit@6 0.9667  Recall@6 0.7222  MRR@6 0.95  MRR@15 0.95
  passage: Hit@6 0.8667  Recall@6 0.4798  MRR@6 0.775  (30 questions with supporting passages)
  as run:  {'recall_at_k': 0.7222, 'precision_at_k': 0.8, 'mrr': 0.95, 'mrr_at_k': 0.95, 'hit_rate': 0.9667}
eval_20261210_211233_bm25_only.jsonl  [bm25_only, index ayurkosha-v2, 2026-12-10T21:12:33, same labels]
  work:    Hit@6 0.9333  Recall@6 0.7889  MRR@6 0.7639  MRR@15 0.7667
  passage: Hit@6 0.6333  Recall@6 0.3059  MRR@6 0.38  (30 questions with supporting passages)
  as run:  {'recall_at_k': 0.7889, 'precision_at_k': 0.6167, 'mrr': 0.7667, 'mrr_at_k': 0.7639, 'hit_rate': 0.9333}
eval_20261210_194920_rrf.jsonl  [rrf, index ayurkosha-v2, 2026-12-10T19:49:19, DIFFERENT labels from the run]
  work:    Hit@6 1.0  Recall@6 0.8389  MRR@6 0.9278  MRR@15 0.9278
  passage: Hit@6 0.9  Recall@6 0.5035  MRR@6 0.6467  (30 questions with supporting passages)
  as run:  {'recall_at_k': 0.8389, 'precision_at_k': 0.7889, 'mrr': 0.9278, 'mrr_at_k': 0.9278, 'hit_rate': 1.0}
eval_20261210_194925_rerank.jsonl  [rerank, index ayurkosha-v2, 2026-12-10T19:49:24, DIFFERENT labels from the run]
  work:    Hit@6 0.9667  Recall@6 0.75  MRR@6 0.8389  MRR@15 0.8419
  passage: Hit@6 0.9667  Recall@6 0.5508  MRR@6 0.7289  (30 questions with supporting passages)
  as run:  {'recall_at_k': 0.75, 'precision_at_k': 0.7222, 'mrr': 0.8419, 'mrr_at_k': 0.8389, 'hit_rate': 0.9667}

| config | Hit@6 work | Recall@6 work | MRR@6 work | Hit@6 passage | Recall@6 passage | MRR@6 passage | MRR@15 work |
|---|---|---|---|---|---|---|---|
| semantic_rerank@12-10T21:27 | 0.967 | 0.783 | 0.844 | 0.967 | 0.569 | 0.748 | 0.847 |
| semantic_only@12-10T21:12 | 0.967 | 0.722 | 0.950 | 0.867 | 0.480 | 0.775 | 0.950 |
| bm25_only@12-10T21:12 | 0.933 | 0.789 | 0.764 | 0.633 | 0.306 | 0.380 | 0.767 |
| rrf@12-10T19:49 | 1.000 | 0.839 | 0.928 | 0.900 | 0.503 | 0.647 | 0.928 |
| rerank@12-10T19:49 | 0.967 | 0.750 | 0.839 | 0.967 | 0.551 | 0.729 | 0.842 |

**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict bound): a chunk counts only if its parent is a supporting passage, or it is within ±1 page of one in the same source file; passage Recall@6 is the share of supporting passages covered, capped at 6/(set size) for large sets. MRR@6 is the headline MRR at both levels (first hit within the top 6). MRR@15 uses the whole 15-deep scored list; n/a for rerank_mmr, whose list is only 6 long.

Work level: rank of the first gold-work chunk

| id | gold | semantic_rerank@12-10T21:27 | semantic_only@12-10T21:12 | bm25_only@12-10T21:12 | rrf@12-10T19:49 | rerank@12-10T19:49 |
|---|---|---|---|---|---|---|
| eval_001 | api | 1 | - | 1 | 2 | 1 |
| eval_002 | api, ashtanga_hridaya | 1 | 1 | 1 | 1 | 1 |
| eval_003 | api, ashtanga_hridaya, sushruta | 1 | 1 | 3 | 1 | 1 |
| eval_004 | api | 3 | 1 | - | 2 | 3 |
| eval_005 | api, sushruta | 1 | 1 | 1 | 1 | 1 |
| eval_006 | api | 1 | 1 | 2 | 1 | 1 |
| eval_007 | api | 1 | 1 | 2 | 1 | 1 |
| eval_008 | api, sushruta | 1 | 1 | 3 | 1 | 1 |
| eval_009 | api, ashtanga_hridaya | 1 | 1 | 12 | 1 | 1 |
| eval_010 | afi | 2 | 1 | 1 | 1 | 2 |
| eval_011 | afi | 1 | 1 | 1 | 1 | 1 |
| eval_012 | afi | 1 | 1 | 1 | 1 | 2 |
| eval_013 | afi | 1 | 1 | 1 | 1 | 1 |
| eval_014 | afi | 1 | 1 | 1 | 1 | 1 |
| eval_015 | afi | 2 | 1 | 2 | 1 | 2 |
| eval_016 | afi, sushruta | 2 | 2 | 1 | 1 | 3 |
| eval_017 | afi | 1 | 1 | 2 | 1 | 1 |
| eval_018 | sushruta, afi | 1 | 1 | 2 | 1 | 1 |
| eval_019 | sushruta, afi | 2 | 1 | 1 | 1 | 2 |
| eval_020 | sushruta, afi | 1 | 1 | 1 | 1 | 1 |
| eval_021 | sushruta, afi | 1 | 1 | 1 | 1 | 1 |
| eval_022 | sushruta, afi | 2 | 1 | 1 | 1 | 2 |
| eval_023 | sushruta, afi | 15 | 1 | 2 | 2 | 11 |
| eval_024 | sushruta | 1 | 1 | 1 | 3 | 1 |
| eval_025 | sushruta, afi | 2 | 1 | 4 | 1 | 1 |
| eval_026 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 |
| eval_027 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 |
| eval_028 | sushruta, ashtanga_hridaya | 1 | 1 | 1 | 1 | 1 |
| eval_029 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 |
| eval_030 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 |

Cells: rank of the first gold-work chunk in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.

Passage level: rank of the first chunk on a supporting passage

| id | gold | semantic_rerank@12-10T21:27 | semantic_only@12-10T21:12 | bm25_only@12-10T21:12 | rrf@12-10T19:49 | rerank@12-10T19:49 |
|---|---|---|---|---|---|---|
| eval_001 | 1 passages | 1 | - | 1 | 2 | 1 |
| eval_002 | 2 passages | 1 | - | - | 2 | 1 |
| eval_003 | 4 passages | 1 | 1 | 3 | 1 | 1 |
| eval_004 | 2 passages | 3 | 1 | - | 3 | 3 |
| eval_005 | 2 passages | 1 | 8 | 6 | 1 | 1 |
| eval_006 | 2 passages | 2 | 1 | 2 | 2 | 2 |
| eval_007 | 1 passages | 1 | 1 | 2 | 1 | 1 |
| eval_008 | 2 passages | 1 | 1 | 5 | 3 | 2 |
| eval_009 | 2 passages | 2 | 1 | - | 1 | 2 |
| eval_010 | 1 passages | 5 | 1 | - | 2 | 5 |
| eval_011 | 1 passages | 1 | 1 | 1 | 1 | 1 |
| eval_012 | 1 passages | 1 | 1 | - | 2 | 2 |
| eval_013 | 1 passages | 1 | 1 | 1 | 1 | 1 |
| eval_014 | 1 passages | 1 | 1 | 5 | 1 | 1 |
| eval_015 | 1 passages | 2 | 1 | - | 1 | 2 |
| eval_016 | 3 passages | 2 | 2 | - | 11 | 3 |
| eval_017 | 51 passages | 1 | 1 | 2 | 1 | 1 |
| eval_018 | 84 passages | 1 | 1 | 3 | 2 | 1 |
| eval_019 | 33 passages | 3 | - | 1 | 9 | 3 |
| eval_020 | 49 passages | 1 | 1 | 3 | 2 | 1 |
| eval_021 | 49 passages | 1 | 1 | 2 | 2 | 1 |
| eval_022 | 15 passages | 2 | 1 | 2 | 1 | 2 |
| eval_023 | 16 passages | 15 | 1 | 10 | 3 | 11 |
| eval_024 | 14 passages | 1 | 2 | - | 5 | 1 |
| eval_025 | 18 passages | 2 | 1 | 13 | 5 | 1 |
| eval_026 | 41 passages | 1 | 1 | 1 | 1 | 1 |
| eval_027 | 41 passages | 1 | 2 | 3 | 1 | 1 |
| eval_028 | 48 passages | 3 | 4 | - | 7 | 3 |
| eval_029 | 33 passages | 4 | 2 | 1 | 1 | 3 |
| eval_030 | 53 passages | 1 | 1 | 1 | 1 | 1 |

Cells: rank of the first chunk hitting a supporting passage (parent id, or ±1 page in the same file) in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.
