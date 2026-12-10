# Comparison: after (with before_20261209_201027)

## Summary

Rescored from the saved traces against the current labels; single run, or mean (min-max) over repeats.

| config | Hit@6 work | Recall@6 work | MRR@6 work | Hit@6 passage | Recall@6 passage | MRR@6 passage | MRR@15 work |
|---|---|---|---|---|---|---|---|
| before:rrf | 0.933 | 0.744 | 0.734 | 0.667 | 0.363 | 0.310 | 0.742 |
| before:rerank | 0.900 | 0.700 | 0.715 | 0.700 | 0.390 | 0.513 | 0.724 |
| rrf | 0.967 | 0.806 | 0.890 | 0.767 | 0.459 | 0.498 | 0.890 |
| rerank | 0.967 | 0.750 | 0.812 | 0.867 | 0.526 | 0.618 | 0.815 |
| rerank_mmr | 0.967 | 0.817 | 0.819 | 0.867 | 0.530 | 0.618 | n/a |
| rerank_hyde | 0.967 (0.967-0.967) | 0.772 (0.767-0.783) | 0.839 (0.839-0.839) | 0.900 (0.900-0.900) | 0.582 (0.576-0.594) | 0.654 (0.647-0.668) | 0.842 (0.842-0.842) |

**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict bound): a chunk counts only if its parent is a supporting passage, or it is within ±1 page of one in the same source file; passage Recall@6 is the share of supporting passages covered, capped at 6/(set size) for large sets. MRR@6 is the headline MRR at both levels (first hit within the top 6). MRR@15 uses the whole 15-deep scored list; n/a for rerank_mmr, whose list is only 6 long.

## Per question: rank of the first gold hit

### Work level: rank of the first gold-work chunk

| id | gold | before:rrf | before:rerank | rrf | rerank | rerank_mmr | rerank_hyde | rerank vs rrf | rerank vs before:rerank |
|---|---|---|---|---|---|---|---|---|---|
| eval_001 | api | 10 | 3 | - | 5 | 4 | 1/1/1 | + | - |
| eval_002 | api, ashtanga_hridaya | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_003 | api, ashtanga_hridaya, sushruta | 3 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_004 | api | 9 | 7 | 2 | 3 | 2 | 3/3/3 | - | + |
| eval_005 | api, sushruta | 3 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_006 | api | 2 | - | 1 | 1 | 1 | 1/1/1 | = | + |
| eval_007 | api | 2 | 8 | 2 | 1 | 1 | 1/1/1 | + | + |
| eval_008 | api, sushruta | 1 | 1 | 2 | 1 | 1 | 1/1/1 | + | = |
| eval_009 | api, ashtanga_hridaya | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_010 | afi | 1 | 2 | 1 | 2 | 2 | 2/2/2 | - | = |
| eval_011 | afi | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_012 | afi | 1 | 2 | 1 | 2 | 2 | 2/2/2 | - | = |
| eval_013 | afi | 2 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_014 | afi | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_015 | afi | 5 | 2 | 1 | 2 | 2 | 2/2/2 | - | = |
| eval_016 | afi, sushruta | 1 | 4 | 1 | 3 | 3 | 3/3/3 | - | + |
| eval_017 | afi | 1 | 6 | 1 | 1 | 1 | 1/1/1 | = | + |
| eval_018 | sushruta, afi | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_019 | sushruta, afi | 2 | 2 | 1 | 1 | 1 | 1/1/1 | = | + |
| eval_020 | sushruta, afi | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_021 | sushruta, afi | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_022 | sushruta, afi | 2 | 1 | 1 | 2 | 2 | 2/2/2 | - | - |
| eval_023 | sushruta, afi | 3 | 5 | 5 | 12 | - | 12/12/12 | - | - |
| eval_024 | sushruta | 3 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_025 | sushruta, afi | 1 | 2 | 1 | 2 | 2 | 2/2/2 | - | = |
| eval_026 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_027 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_028 | sushruta, ashtanga_hridaya | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_029 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_030 | ashtanga_hridaya, sushruta | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |

rerank vs rrf: better 3, worse 8, same 19, neither finds gold 0

rerank vs before:rerank: better 6, worse 3, same 21, neither finds gold 0

Cells: rank of the first gold-work chunk in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.

### Passage level: rank of the first chunk on a supporting passage

| id | gold | before:rrf | before:rerank | rrf | rerank | rerank_mmr | rerank_hyde | rerank vs rrf | rerank vs before:rerank |
|---|---|---|---|---|---|---|---|---|---|
| eval_001 | 1 passages | - | - | - | - | - | 2/1/2 | . | . |
| eval_002 | 2 passages | 6 | 1 | - | 1 | 1 | 1/1/1 | + | = |
| eval_003 | 4 passages | 10 | 1 | 4 | 1 | 1 | 1/1/1 | + | = |
| eval_004 | 2 passages | - | - | 3 | 3 | 2 | 3/3/3 | = | + |
| eval_005 | 2 passages | - | - | 1 | 1 | 1 | 1/1/1 | = | + |
| eval_006 | 2 passages | 3 | - | 1 | 2 | 3 | 2/2/2 | - | + |
| eval_007 | 1 passages | - | - | 6 | 1 | 1 | 1/1/1 | + | + |
| eval_008 | 2 passages | 8 | 1 | 2 | 2 | 2 | 1/1/1 | = | - |
| eval_009 | 2 passages | 1 | 2 | 1 | 2 | 2 | 2/2/2 | - | = |
| eval_010 | 1 passages | - | - | 2 | 5 | 5 | 5/5/6 | - | + |
| eval_011 | 1 passages | 2 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_012 | 1 passages | 2 | 3 | 4 | 2 | 2 | 2/2/2 | + | + |
| eval_013 | 1 passages | 2 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_014 | 1 passages | 5 | 1 | 2 | 1 | 1 | 1/1/1 | + | = |
| eval_015 | 1 passages | 5 | 2 | 1 | 2 | 2 | 2/2/2 | - | = |
| eval_016 | 3 passages | - | 5 | 11 | 3 | 3 | 3/3/3 | + | + |
| eval_017 | 51 passages | 1 | 7 | 1 | 1 | 1 | 1/1/1 | = | + |
| eval_018 | 84 passages | 4 | 1 | 4 | 1 | 1 | 1/1/1 | + | = |
| eval_019 | 33 passages | 2 | 3 | 8 | 2 | 2 | 2/2/2 | + | + |
| eval_020 | 49 passages | 3 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_021 | 49 passages | 3 | 1 | 2 | 1 | 1 | 1/1/1 | + | = |
| eval_022 | 15 passages | 2 | 1 | 1 | 2 | 2 | 2/2/2 | - | - |
| eval_023 | 16 passages | 4 | 5 | 6 | 12 | - | 12/12/12 | - | - |
| eval_024 | 14 passages | 5 | 1 | 3 | 1 | 1 | 1/1/1 | + | = |
| eval_025 | 18 passages | 3 | 2 | 5 | 2 | 2 | 2/2/2 | + | = |
| eval_026 | 2 passages | 1 | 1 | 1 | 1 | 1 | 1/1/1 | = | = |
| eval_027 | 2 passages | 9 | 10 | 12 | - | - | -/-/- | - | - |
| eval_028 | 2 passages | 5 | 3 | 7 | 3 | 3 | 3/3/3 | + | = |
| eval_029 | 2 passages | 1 | 2 | 1 | 3 | 3 | 4/3/4 | - | - |
| eval_030 | 3 passages | - | - | - | - | - | -/-/- | . | . |

rerank vs rrf: better 12, worse 8, same 8, neither finds gold 2

rerank vs before:rerank: better 9, worse 5, same 14, neither finds gold 2

Cells: rank of the first chunk hitting a supporting passage (parent id, or ±1 page in the same file) in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.
