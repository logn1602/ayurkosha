"""
AyurKosha — Run Evaluation Suite
CLI entry point for quality evaluation.

Run (retrieval only, free):  python scripts/run_eval.py --retrieval-only
Run (generation, needs $):   python scripts/run_eval.py --generation-only
Run (everything + judge):    python scripts/run_eval.py --judge
Default (retrieval + gen):   python scripts/run_eval.py
Continue a stopped run:      python scripts/run_eval.py --resume data/eval/eval_results/<run>.json
One retriever only:          python scripts/run_eval.py --retrieval-only --retrievers semantic
Cap the rerank calls:        python scripts/run_eval.py --retrieval-only --max-reranks 30

Results are saved after every question. A run that stops (quota, network,
Ctrl-C) keeps its finished questions; --resume runs only the rest, with the
saved run's own settings. Each run also writes a .log file beside its results
with every warning, retry and skipped rerank.
"""

import argparse
import json
import logging
import sys
from pathlib import Path

# Ensure the project root is importable when run directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# 【N】 citation markers can appear in printed answers; force UTF-8 so the
# Windows console (cp1252) doesn't choke.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover
    pass

from src.evaluation.run_eval import (
    DEFAULT_DATASET,
    DEFAULT_OUTPUT_DIR,
    PIPELINES,
    RETRIEVERS,
    resume_settings,
    run_eval,
)

# Settings a resumed run takes from the saved run; giving them with --resume is an error.
RUN_SETTING_FLAGS = ("dataset", "output", "retrieval_only", "generation_only", "judge", "hyde", "pipeline", "top_k",
                     "retrievers")


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Run the AyurKosha evaluation suite.")
    parser.add_argument("--dataset", default=None,
                        help=f"Path to the eval dataset JSON (default {DEFAULT_DATASET}).")
    parser.add_argument("--output", default=None,
                        help=f"Directory for timestamped result files (default {DEFAULT_OUTPUT_DIR}).")
    parser.add_argument("--resume", metavar="RUN", default=None,
                        help="Continue a stopped run (its .json or .jsonl results file) with its own settings: "
                             "finished questions are kept, only the rest are run.")
    parser.add_argument("--retrieval-only", action="store_true",
                        help="Only retrieval metrics (no Anthropic cost).")
    parser.add_argument("--generation-only", action="store_true",
                        help="Only generation metrics (needs Anthropic credits).")
    parser.add_argument("--judge", action="store_true",
                        help="Also run the Claude LLM judge (needs credits).")
    parser.add_argument("--hyde", action="store_true",
                        help="Add a HyDE passage to semantic retrieval (one cheap Claude call per question).")
    parser.add_argument("--allow-rerank-skips", action="store_true",
                        help="Exit 0 even if some questions skipped rerank (run is still marked INVALID).")
    parser.add_argument("--no-embed-cache", action="store_true",
                        help="Don't use the disk embedding cache (data/cache/embedding_cache.json).")
    parser.add_argument("--pipeline", choices=PIPELINES, default=None,
                        help="Ranked list to score: RRF only, + Cohere rerank (default), or + MMR.")
    parser.add_argument("--top-k", type=int, default=None,
                        help="Retrieval cutoff k (default settings.top_k_final).")
    parser.add_argument("--retrievers", nargs="+", choices=RETRIEVERS, default=None,
                        help="Retrievers to fuse (default: semantic bm25). Give one to leave the other out.")
    parser.add_argument("--max-reranks", type=int, default=None, metavar="N",
                        help="Send at most N Cohere rerank requests, retries included; later questions skip "
                             "rerank with reason 'cap hit' (and can be finished with --resume).")
    args = parser.parse_args(argv)

    if args.resume:
        given = [f"--{name.replace('_', '-')}" for name in RUN_SETTING_FLAGS if getattr(args, name) not in (None, False)]
        if given:
            parser.error(f"--resume reuses the saved run's settings; drop {', '.join(given)}.")
        run_kwargs = resume_settings(args.resume)
    else:
        if args.retrieval_only and args.generation_only:
            parser.error("--retrieval-only and --generation-only are mutually exclusive.")
        mode = "both"
        if args.retrieval_only:
            mode = "retrieval"
        elif args.generation_only:
            mode = "generation"
        run_kwargs = {"dataset_path": args.dataset or str(DEFAULT_DATASET), "mode": mode, "judge": args.judge,
                      "k": args.top_k, "use_hyde": args.hyde, "pipeline": args.pipeline or "rerank",
                      "retrievers": args.retrievers or list(RETRIEVERS)}

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    print("AyurKosha: Evaluation Suite")
    print("=" * 50)
    if args.resume:
        print(f"Resuming: {args.resume}")
    print(f"Mode: {run_kwargs['mode']}  |  Pipeline: {run_kwargs['pipeline']}  |  "
          f"Retrievers: {'+'.join(run_kwargs['retrievers'])}  |  "
          f"Judge: {run_kwargs['judge']}  |  HyDE: {run_kwargs['use_hyde']}")
    print("=" * 50)

    payload = run_eval(
        output_dir=args.output or str(DEFAULT_OUTPUT_DIR),
        embed_cache=not args.no_embed_cache,
        max_reranks=args.max_reranks,
        **run_kwargs,
    )

    print("\nSUMMARY")
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))
    print(f"\nSaved to: {payload['saved_to']}")
    if payload.get("log_file"):
        print(f"Log: {payload['log_file']}")

    skips = payload["summary"]["rerank_skips"]
    print(f"Rerank skips: {skips}/{payload['summary']['n_questions']}  |  Status: {payload['status']}")
    for r in payload.get("results", []):
        if r.get("rerank_skipped"):
            skip = r.get("rerank_skip") or {}
            print(f"  {r.get('id')}: {skip.get('reason', 'unknown')} ({skip.get('error') or 'no error text'})")
    if payload["status"] == "INVALID" and not args.allow_rerank_skips:
        print("Run INVALID: some questions were scored on unranked results. Re-run just those with "
              f"--resume {payload['saved_to']}, or pass --allow-rerank-skips to accept.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
