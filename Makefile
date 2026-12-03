PYTHON ?= python3
VENV   ?= .venv
BIN     = $(VENV)/bin

.PHONY: install test lint baseline selfcheck

$(BIN)/synora:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -q -e . pytest ruff

install: $(BIN)/synora

test: install
	$(BIN)/python -m pytest -q

lint: install
	$(BIN)/ruff check synora tests
	$(BIN)/ruff format --check synora tests

baseline: install
	$(BIN)/synora baseline

selfcheck: install
	$(BIN)/synora selfcheck
