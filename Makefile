PYTHON ?= python3
VENV   ?= .venv
BIN     = $(VENV)/bin
RUN_ID ?= $(shell ls -t runs 2>/dev/null | head -1)
ALL_RUNS ?= $(shell ls runs 2>/dev/null)
RUN_FLAGS = $(foreach run,$(ALL_RUNS),--run-id $(run))
AMBITION ?= standard

JUDGE_IMAGE ?= synora-judge
JUDGE_USER  ?= --user $(shell id -u):$(shell id -g) --group-add $(shell stat -c %g /var/run/docker.sock 2>/dev/null || echo 0)
JUDGE_FLAGS ?=

.PHONY: install test lint baseline selfcheck forge replay review select report serve ui judge judge-steps

$(BIN)/synora:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -q -e ".[models]" pytest ruff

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

forge: install          ## live run: needs GEMINI_API_KEY (AMBITION=hard for harder tasks)
	$(BIN)/synora forge --run-id $(RUN_ID) --ambition $(AMBITION)

replay: install         ## same run from its cassette: no key, no model traffic
	$(BIN)/synora forge --run-id $(RUN_ID) --replay

review: install         ## maintainer review of every accepted task (cassette first)
	$(BIN)/synora review $(RUN_FLAGS)

select: install
	$(BIN)/synora select $(RUN_FLAGS)

report: install
	$(BIN)/synora report

serve: install
	$(BIN)/synora serve

ui:                     ## rebuild synora/ui/report.html from ui/
	cd ui && npm ci && npm run build

# Everything a judge needs, in one container: lock the baseline, replay every recorded
# run through every gate, replay the maintainer reviews, pick and validate the shipped
# tasks, write the report, and show that tasks/ came out byte for byte the same as the
# committed copy. No model key is needed: every model answer comes from the cassettes.
judge:
	docker build -f docker/judge.Dockerfile -t $(JUDGE_IMAGE) .
	mkdir -p .synora-cache/tmp .synora-cache/home
	docker run --rm $(JUDGE_USER) $(JUDGE_FLAGS) \
	  -v /var/run/docker.sock:/var/run/docker.sock \
	  -v "$(CURDIR)":"$(CURDIR)" -w "$(CURDIR)" \
	  -e PYTHONPATH="$(CURDIR)" -e TMPDIR="$(CURDIR)/.synora-cache/tmp" -e HOME="$(CURDIR)/.synora-cache/home" \
	  --entrypoint make $(JUDGE_IMAGE) judge-steps ALL_RUNS="$(ALL_RUNS)" SYNORA="python -m synora.cli"

SYNORA ?= $(BIN)/synora
judge-steps:
	$(SYNORA) baseline
	for run in $(ALL_RUNS); do $(SYNORA) forge --run-id $$run --replay --no-harbor || exit 1; done
	$(SYNORA) review $(RUN_FLAGS) --replay
	$(SYNORA) select $(RUN_FLAGS)
	$(SYNORA) report
	git -c safe.directory='*' diff --exit-code --stat -- tasks/ && echo "tasks/ reproduced byte for byte"
