# Comparison: before

## Summary

Rescored from the saved traces against the current labels; single run, or mean (min-max) over repeats.

| config | Hit@6 work | Recall@6 work | MRR@6 work | Hit@6 passage | Recall@6 passage | MRR@6 passage | MRR@15 work |
|---|---|---|---|---|---|---|---|
| rrf | 0.933 | 0.744 | 0.734 | 0.667 | 0.363 | 0.310 | 0.742 |
| rerank | 0.900 | 0.700 | 0.715 | 0.700 | 0.390 | 0.513 | 0.724 |

**Work level** (lenient bound): any chunk of a gold work counts. **Passage level** (strict bound): a chunk counts only if its parent is a supporting passage, or it is within ±1 page of one in the same source file; passage Recall@6 is the share of supporting passages covered, capped at 6/(set size) for large sets. MRR@6 is the headline MRR at both levels (first hit within the top 6). MRR@15 uses the whole 15-deep scored list; n/a for rerank_mmr, whose list is only 6 long.

## Per question: rank of the first gold hit

### Work level: rank of the first gold-work chunk

| id | gold | rrf | rerank | rerank vs rrf |
|---|---|---|---|---|
| eval_001 | api | 10 | 3 | + |
| eval_002 | api, ashtanga_hridaya | 1 | 1 | = |
| eval_003 | api, ashtanga_hridaya, sushruta | 3 | 1 | + |
| eval_004 | api | 9 | 7 | + |
| eval_005 | api, sushruta | 3 | 1 | + |
| eval_006 | api | 2 | - | - |
| eval_007 | api | 2 | 8 | - |
| eval_008 | api, sushruta | 1 | 1 | = |
| eval_009 | api, ashtanga_hridaya | 1 | 1 | = |
| eval_010 | afi | 1 | 2 | - |
| eval_011 | afi | 1 | 1 | = |
| eval_012 | afi | 1 | 2 | - |
| eval_013 | afi | 2 | 1 | + |
| eval_014 | afi | 1 | 1 | = |
| eval_015 | afi | 5 | 2 | + |
| eval_016 | afi, sushruta | 1 | 4 | - |
| eval_017 | afi | 1 | 6 | - |
| eval_018 | sushruta, afi | 1 | 1 | = |
| eval_019 | sushruta, afi | 2 | 2 | = |
| eval_020 | sushruta, afi | 1 | 1 | = |
| eval_021 | sushruta, afi | 1 | 1 | = |
| eval_022 | sushruta, afi | 2 | 1 | + |
| eval_023 | sushruta, afi | 3 | 5 | - |
| eval_024 | sushruta | 3 | 1 | + |
| eval_025 | sushruta, afi | 1 | 2 | - |
| eval_026 | ashtanga_hridaya, sushruta | 1 | 1 | = |
| eval_027 | ashtanga_hridaya, sushruta | 1 | 1 | = |
| eval_028 | sushruta, ashtanga_hridaya | 1 | 1 | = |
| eval_029 | ashtanga_hridaya, sushruta | 1 | 1 | = |
| eval_030 | ashtanga_hridaya, sushruta | 1 | 1 | = |

rerank vs rrf: better 8, worse 8, same 14, neither finds gold 0

Cells: rank of the first gold-work chunk in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.

### Passage level: rank of the first chunk on a supporting passage

| id | gold | rrf | rerank | rerank vs rrf |
|---|---|---|---|---|
| eval_001 | 1 passages | - | - | . |
| eval_002 | 2 passages | 6 | 1 | + |
| eval_003 | 4 passages | 10 | 1 | + |
| eval_004 | 2 passages | - | - | . |
| eval_005 | 2 passages | - | - | . |
| eval_006 | 2 passages | 3 | - | - |
| eval_007 | 1 passages | - | - | . |
| eval_008 | 2 passages | 8 | 1 | + |
| eval_009 | 2 passages | 1 | 2 | - |
| eval_010 | 1 passages | - | - | . |
| eval_011 | 1 passages | 2 | 1 | + |
| eval_012 | 1 passages | 2 | 3 | - |
| eval_013 | 1 passages | 2 | 1 | + |
| eval_014 | 1 passages | 5 | 1 | + |
| eval_015 | 1 passages | 5 | 2 | + |
| eval_016 | 3 passages | - | 5 | + |
| eval_017 | 51 passages | 1 | 7 | - |
| eval_018 | 84 passages | 4 | 1 | + |
| eval_019 | 33 passages | 2 | 3 | - |
| eval_020 | 49 passages | 3 | 1 | + |
| eval_021 | 49 passages | 3 | 1 | + |
| eval_022 | 15 passages | 2 | 1 | + |
| eval_023 | 16 passages | 4 | 5 | - |
| eval_024 | 14 passages | 5 | 1 | + |
| eval_025 | 18 passages | 3 | 2 | + |
| eval_026 | 2 passages | 1 | 1 | = |
| eval_027 | 2 passages | 9 | 10 | - |
| eval_028 | 2 passages | 5 | 3 | + |
| eval_029 | 2 passages | 1 | 2 | - |
| eval_030 | 3 passages | - | - | . |

rerank vs rrf: better 15, worse 8, same 1, neither finds gold 6

Cells: rank of the first chunk hitting a supporting passage (parent id, or ±1 page in the same file) in the scored list (1 = top; '-' = not in it). Hit@k and MRR@k count only ranks <= k; the full-list MRR counts every rank.
