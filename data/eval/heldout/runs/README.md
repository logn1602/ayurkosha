# Held-out runs

The held-out set (`../eval_heldout.json`, 20 questions) was run once with the final
pipeline on 2026-12-10, after all tuning on the main 30. Its labels were final before
the first run: the chapter rule and the eval_119 header fix were applied first.

| Folder | Setup | Configs | Cohere calls |
|---|---|---|---|
| `heldout_20261210_204740` | current: index ayurkosha-v2 and the live stores (headers, font map, folding, glued-word split, header items in BM25) | rrf, rerank | 20 query embeds, 20 reranks |
| `before_setup_20261210_205317` | the setup before this work: index ayurkosha and the stores from `data/cache/backup_20261210_022559/`, every new text flag off | rrf, rerank | 20 reranks (queries cached) |
| `single_retriever_20261210_211223` | current | semantic_only, bm25_only | none (queries cached) |
| `semantic_rerank_20261210_212743` | current, BM25 left out, semantic top 100 | semantic_rerank | 20 reranks (queries cached) |
| `synonym_cleanup_20261212_234432` | before and after the 2026-12-12 herb synonym edit and BM25 rebuild | rrf | none (queries cached) |
| `rerank_recheck_20261213_145005` | current, after the synonym edit | rerank, bm25_only, semantic_only | 21 rerank requests (queries cached) |

The old-setup folder was run in one Python process that set the old flags, opened a
read-only handle to the old index and loaded the old stores from the backup; `.env`,
`data/cache` and ayurkosha-v2 were not touched (the embedding cache was read only: all
20 queries were cached). Embeds, index creation and Pinecone writes were blocked. The
same runner reproduced the committed main-set `before` rrf run exactly (30 of 30
fused lists identical).

The single-retriever folder is the rrf pipeline with one leg left out: the other retriever
returns nothing, so RRF over the one remaining list keeps its order, cut to the same 15.
It was run in one process where building a Cohere or LLM client, an uncached
embed, rerank, MMR, HyDE and Pinecone writes all raised; the embedding cache was the same
file before and after. The same runner with both legs reproduced the committed hybrid rrf
runs exactly (20 of 20 fused lists held out, 30 of 30 main). The main-set runs are in
`../../runs/single_retriever_20261210_211223/`.

The semantic-rerank folder is the rerank pipeline with BM25 left out and semantic search
taken to its top 100 (`semantic_retrieve_n` set to 100 in that process only; the run
header records it), so the reranker gets a 100-chunk pool like the hybrid's 50 + 50
(which averages 92 unique chunks held out and 94.6 main, since the legs overlap). Rerank
attempts were counted and capped at one per question; LLM clients, uncached embeds, MMR,
HyDE and Pinecone writes raised. The rule was fixed before the run: drop BM25 only if
semantic + rerank matches or beats hybrid + rerank on main-set passage MRR@6 and Hit@6,
with the held-out set as confirmation, not a tiebreaker. The main-set run is in
`../../runs/semantic_rerank_20261210_212743/`. Its first pass left eval_030 unranked: the
cap of 30 attempts was used up, either by a retry on an earlier question or by a failed
call on eval_030 itself, and the warning that would say which was not kept. It was
resumed in place for eval_030 only, with a cap of 1, and that one call succeeded; the
other 29 questions are unchanged. 51 reranks in all.

Each folder's `per_question.md` is `scripts/rescore.py --per-question` against the
held-out labels; the single-retriever and semantic-rerank ones also have the current
rrf and rerank columns (semantic-rerank also the single-retriever ones).

## Results (final labels)

| Set | Setup | Pipeline | Work Hit@6 | Work MRR@6 | Passage Hit@6 | Passage MRR@6 | Passage Recall@6 |
|---|---|---|---|---|---|---|---|
| main | old setup | rrf | 0.933 | 0.734 | 0.700 | 0.343 | 0.333 |
| main | old setup | rerank | 0.900 | 0.715 | 0.767 | 0.555 | 0.370 |
| main | current | semantic only | 0.967 | 0.950 | 0.867 | 0.775 | 0.480 |
| main | current | BM25 only | 0.933 | 0.764 | 0.633 | 0.380 | 0.306 |
| main | current | semantic + rerank (top 100) | 0.967 | 0.844 | 0.967 | 0.748 | 0.569 |
| main | current | rrf | 1.000 | 0.928 | 0.900 | 0.647 | 0.503 |
| main | current | rerank | 0.967 | 0.839 | 0.967 | 0.729 | 0.551 |
| held-out | old setup | rrf | 0.850 | 0.767 | 0.600 | 0.362 | 0.216 |
| held-out | old setup | rerank | 0.900 | 0.750 | 0.800 | 0.646 | 0.418 |
| held-out | current | semantic only | 1.000 | 0.950 | 0.850 | 0.762 | 0.518 |
| held-out | current | BM25 only | 0.900 | 0.808 | 0.600 | 0.272 | 0.264 |
| held-out | current | semantic + rerank (top 100) | 1.000 | 0.850 | 0.950 | 0.725 | 0.654 |
| held-out | current | rrf | 1.000 | 0.917 | 0.850 | 0.662 | 0.527 |
| held-out | current | rerank | 1.000 | 0.883 | 0.950 | 0.796 | 0.642 |

Main-set rows are the committed `before`, `recheck`, `single_retriever` and
`semantic_rerank` runs scored against the final labels. With 20 questions, one question moves Hit@6 by 0.05.

- **Old setup to current:** passage MRR@6 with rrf 0.362 to 0.662 on the held-out set,
  0.343 to 0.647 on the main set; with rerank 0.646 to 0.796 held out, 0.555 to 0.729
  main. On the held-out set no question drops out of the top 6 under either pipeline;
  the only slips are under rrf (eval_114 1 to 2 at both levels, eval_119 passage 1 to 2).
- **Rerank over rrf (current):** passage MRR@6 +0.133 held out, +0.082 main; work MRR@6
  -0.033 held out, -0.089 main. Rerank misses eval_120 on both setups (passage rank 1
  under rrf; 9 under rerank on the old setup, 8 now): it prefers general
  dosha-subduing treatment text to the seasonal elimination passage. Listed as a known
  weak spot in the top-level README.
- **One retriever at a time (current):** semantic search alone has the best passage
  MRR@6 of the lists without rerank (0.762 held out, 0.775 main) and is above the full
  pipeline on the main set (0.729). Fusing in BM25 lowers it to 0.662 held out and 0.647
  main: of the questions semantic search alone answers at rank 1, rrf moves 5 of 14 held
  out and 10 of 21 main down, mostly to rank 2 or 3. BM25 alone is far behind (0.272,
  0.380). The reranker scores the whole fused list (50 chunks from each leg), not just
  its top 15. It brings into the top 6 eval_101, 106 and 115 held out and eval_001, 002,
  005 and 019 main, all outside the top 6 under semantic search alone, and loses only
  eval_120 and eval_023 (the two known weak spots). Checked offline, the first gold
  chunk it ranks is only in the BM25 list for eval_001 (BM25 rank 27) and eval_101 (16);
  for the other five it is in the semantic list below the top 6 (ranks 7 to 23), and for
  eval_002 and 005 in the BM25 list too. So most of the rerank gain over semantic search
  alone comes from reading deeper into the semantic list.
- **Semantic + rerank, BM25 left out:** main set passes the rule (passage MRR@6 0.748 vs
  0.729, Hit@6 0.967 for both; eval_001 comes back at rank 1 from semantic rank 56). The
  held-out set does not confirm it: MRR@6 0.725 vs 0.796, Hit@6 0.950 for both. It loses
  eval_101 (rank 1 to out of the list: the Yashti monograph, which lists the names
  "liquorice root" and "mulethi", is not in semantic search's top 100; BM25 has it at
  16) and moves eval_106 from 3 to 6 and eval_112 from 1 to 2; it brings eval_120 into
  the top 6 (8 to 6). On the main set eval_008 and 012 go from 2 to 1, eval_016 3 to 2,
  eval_025 1 to 2, eval_029 3 to 4 and eval_023 11 to 15. Not confirmed, so BM25 stays
  and the pipeline is unchanged.
- **Header items in BM25 (rrf, run in memory without them):** passage MRR@6 0.571 to
  0.662 held out, no question slipping; 0.576 to 0.647 main, with five slips inside the
  top 6.
- **Chapter rule:** of the five held-out rows it changed (eval_116 to 120), it decides
  one result: eval_120 under rrf (rank 15 under page-level gold, 1 under chapter gold).
  Under rerank no held-out result changes.

## Synonym cleanup

`synonym_cleanup_20261212_234432` holds the held-out rrf runs for the 2026-12-12 herb
synonym edit (setup and main-set result in `../../runs/README.md`). Passage MRR@6 goes
from 0.662 to 0.637, Hit@6 unchanged (work 1.0, passage 0.85). The one change is eval_103
(Arjuna), rank 1 to 2 at work and passage level. A Sushruta index page (vol. 3, p. 441)
lost the Nimba names it got through "Arishta" and, now shorter, edges past the gold
Pharmacopoeia page (fused scores 0.0308 vs 0.0306). Restoring Krishna made no difference
here. No question drops out of the top 6, but passage MRR falls, so the edit does not pass
the rule; it was merged anyway on 2026-12-13 as a data fix, by the user's decision.

## Rerank recheck

`rerank_recheck_20261213_145005` holds the held-out runs of the 2026-12-13 recheck (setup
in `../../runs/README.md`). The rerank run was capped at 20 requests. Its first request was
rate limited (it followed the main set's 30) and the retry counted against the cap, so
eval_120 was left unranked and the run INVALID. It was resumed in place for eval_120 only
(1 more request, which succeeded) and is now VALID; the trace header lists the resolved
skip under `rerank_skips_resolved`.

Rerank is unchanged: passage MRR@6 0.796, Hit@6 0.950, the same first-hit rank for every
question (eval_120 still at 8). Semantic only is unchanged. BM25 only goes from MRR@6 0.272
to 0.283 and Hit@6 0.600 to 0.650: eval_102 enters the top 6 (8 to 5) and eval_104 moves
from 6 to 5.
