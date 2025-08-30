# ---------- Development -----------------------------------------------------------------
dev:
	uvicorn backend.main:app --reload

ui:
	streamlit run frontend/app.py

# ---------- Testing ----------------------------------------------------------------------
test:
	pytest -q

rag-test:
	pytest -q tests/test_rag.py

lint:
	ruff check .

# ---------- Seed -------------------------------------------------------------------------
seed:
	python -m backend.seed

# ---------- Offline prep -----------------------------------------------------------------
prep-offline:
	python scripts/prep_offline.py --cache

itest:
	pytest -q -k integration

lint:
 	ruff check .