# One command per task. On Windows without make, use the equivalent `npm run` scripts in
# package.json at the repo root (npm run ingest | dev | test | eval).
PY ?= $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python,$(if $(wildcard .venv/bin/python),.venv/bin/python,python))

.PHONY: install fetch ingest dev api web test lint format eval

install:
	$(PY) -m pip install -r requirements-dev.txt
	cd frontend && npm ci

fetch:            ## re-download the public documents listed in scripts/fetch_sources.py
	$(PY) scripts/fetch_sources.py

ingest:           ## rebuild the Chroma index from data/sources.yaml
	$(PY) -m app.ingest

api:
	$(PY) -m uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm run dev

dev:              ## API on :8000 and the web app on :5173
	$(MAKE) -j2 api web

test:
	$(PY) -m pytest
	cd frontend && npm test

lint:
	$(PY) -m ruff check app eval tests scripts
	$(PY) -m black --check app eval tests scripts
	cd frontend && npm run typecheck

format:
	$(PY) -m ruff check --fix app eval tests scripts
	$(PY) -m black app eval tests scripts

eval:             ## run the evaluation and write eval/results-<writer>.json
	$(PY) -m eval.run
