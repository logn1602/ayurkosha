# =============================================================
# AyurKosha — Makefile
# =============================================================

.PHONY: install install-dev setup synonyms catalog ingest seed serve serve-prod \
        eval eval-retrieval eval-generation test test-tokenizer clean

# ── Setup ──────────────────────────────────────────────────
install:
	pip install -r requirements.txt
	python -c "import nltk; nltk.download('punkt')"

install-dev:
	pip install -r requirements-dev.txt
	python -c "import nltk; nltk.download('punkt')"

setup: install
	cp -n .env.example .env || true
	@echo "✅ Setup complete. Edit .env with your API keys."

# ── Data ───────────────────────────────────────────────────
synonyms:
	python scripts/build_synonyms.py

catalog:
	python scripts/catalog_data.py

ingest:
	python scripts/run_ingestion.py

seed:
	python scripts/seed_data.py

# ── Server ─────────────────────────────────────────────────
serve:
	uvicorn api.main:app --reload --port 8000

serve-prod:
	uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 4

# ── Evaluation ─────────────────────────────────────────────
# WARNING: `make eval` costs money. For every question it makes one Cohere
# rerank call and one Claude Sonnet call (answer generation), plus one Cohere
# embed call for the MMR candidates the first time: 30 + 30 + up to 30 on the
# current 30-question dataset. eval-generation costs the same. eval-retrieval
# skips Claude but still makes the 30 rerank calls.
eval:
	python scripts/run_eval.py --dataset data/eval/eval_dataset.json \
	                           --output data/eval/eval_results/

eval-retrieval:
	python scripts/run_eval.py --retrieval-only

eval-generation:
	python scripts/run_eval.py --generation-only

# ── Testing ────────────────────────────────────────────────
test:
	pytest tests/ -v

test-tokenizer:
	pytest tests/test_tokenizer.py -v

# ── Cleanup ────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
