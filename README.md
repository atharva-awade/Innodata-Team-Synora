# Synora

Synora is a contract-first factory for feature-development tasks. It reads
[pallets/click](https://github.com/pallets/click) at release 8.5.1 and produces
task packages in the [Harbor](https://harborframework.com) 0.25 format. Each
package is validated by Harbor itself (the untouched repository scores 0.0, the
reference implementation scores 1.0) and by gates that check whether its tests
would notice a wrong implementation.

Built for Track 1 (Coding Task Factory) of the Innodata AI Hackathon by Team Synora.

## How a task is made

```
map the repository ─► propose features per behaviour axis
                      │
                      ▼
                   contract (clauses C1..Cn, interface, examples)
             ┌────────┼─────────────────┐
             ▼        ▼                 ▼
       instruction   tests            patch
                   (never sees      (never sees
                    the patch)       the tests)
             └────────┼─────────────────┘
                      ▼
   gates ─► failures routed back to the author who has to fix them
                      ▼
   package ─► harbor lint, nop, oracle ─► portfolio selection
```

The instruction, the hidden tests and the reference patch are written from one
contract by separate authors. When a feature test fails, a referee decides
whether the test or the implementation disagrees with the contract and sends the
failure to that side only. Every model call is stored in a cassette keyed by the
full request, so a run can be replayed offline.

### Gates

| Gate | What it proves |
| --- | --- |
| Baseline lock | The base commit builds in Docker and its suite passes on three runs, in file order and shuffled, with networking off. Only tests that pass every time become regression tests. |
| Execution | Feature tests fail at base and pass with the patch. Guard tests (existing behaviour next to the feature) pass both ways. Every locked test still passes. |
| Traceability | Every clause has a test named after it, every test names a clause, and every new public name or asserted message a test relies on appears in the instruction or already exists in the library. |
| Strength | In a lab image with the patch applied: which added lines the feature tests execute, and a kill matrix over AST mutants of the patch's own lines plus one decoy implementation per clause that breaks only that clause. A model triages surviving mutants as equivalent, outside the contract, or a real gap; gaps go back to the test author as behaviour hints that never quote code. |
| Order | The full suite runs again with the patch under two shuffle seeds. |
| Upstream absence | The feature tests also fail on the newest commit of click's main branch, so the feature does not already exist. |
| Harbor | `harbor lint --select ALL` is clean, `nop` scores 0.0, `oracle` scores 1.0. |
| Blind solver | Harbor's own `gemini-cli` agent attempts each shipped task k times per model. The pattern of solves sets a difficulty tier, and a clause that every attempt misses is flagged for wording review. |

### Choosing five

Accepted tasks are fingerprinted by what they touch, not what they are called:
behaviour axis, the library symbols the patch lands in, the existing tests that
exercise those symbols, and clause vocabulary. Selection is greedy max-min: the
highest-quality task first, then repeatedly the task farthest from everything
already chosen. The distance matrix and the order are kept in
`evidence/portfolio.json`.

## Grading inside a task

`tests/test.sh` runs `tests/grade.py` in a separate verifier container that
starts from the pristine image. Only the agent's `src/` tree is copied in, so the
upstream tests and their configuration are always the ones from the base commit.

- Any `pass_to_pass` test that does not pass: reward 0.0.
- Otherwise: the share of `fail_to_pass` tests that pass.

`/logs/verifier/reward.json` carries the reward; `summary.json` next to it lists
the failing tests.

## Quick start

Requirements: Docker, Python 3.12+, git. Node 22 only to rebuild the UI.

```bash
make install      # local virtualenv with synora, harbor==0.25.0 and google-genai
make test         # unit tests for the pipeline itself
make baseline     # build the click 8.5.1 image and lock its passing tests
make selfcheck    # fixture task through the execution gate, harbor lint, nop and oracle
```

Generate tasks (needs `GEMINI_API_KEY`):

```bash
synora forge --run-id r1 --per-axis 2   # two candidates on each of the eight axes
synora select --run-id r1               # pick five, copy them to tasks/, rerun nop and oracle
synora solve                            # blind solver and difficulty tiers
synora report                           # report/index.html
```

Replay a recorded run with no key and no model traffic:

```bash
synora forge --run-id r1 --replay
```

### Judge mode

```bash
make judge
```

Builds one container with Python, Harbor and the Docker CLI, shares the host's
Docker socket, and runs: baseline lock, the recorded run replayed through every
gate, selection, the Harbor matrix on the shipped tasks, and the report. It ends
by checking that `tasks/` came out byte for byte the same as the committed copy.

### Control room

`report/index.html` is a single self-contained page: open it from disk. While a
run is going, `synora serve` serves the same page and streams the ledger into it.

### Building behind a TLS-inspecting proxy

If the machine reaches the internet only through such a proxy, set
`SYNORA_BUILD_PROXY` (the proxy URL) and `SYNORA_BUILD_CA_BUNDLE` (a PEM bundle
that includes the proxy's CA). Synora then builds a local twin of the
environment image with the proxy settings added after `FROM`, and points Harbor
at it as a prebuilt image. Shipped task packages always keep the canonical
Dockerfile.

## Layout

```
synora/
  forge.py         the factory loop: authors, gates, repair rounds
  authoring/       contract, instruction, test, patch, referee, decoy and triage authors
  gates/           execution, traceability, mutation, strength (lab runner), upstream
  harbor/          packager, image builder, validator, in-task grading assets
  portfolio.py     fingerprints and max-min selection
  solver.py        blind solver through Harbor's gemini-cli agent
  report.py        evidence report data; serve.py streams it live
  llm.py           Gemini client with the record-and-replay cassette
ui/                control room source (React, Vite, Tailwind)
tests/             unit tests, fixtures, and an opt-in Docker test of the whole loop
docker/            judge image
evidence/          baseline lock, repository map, Harbor job logs, gate results
runs/              per-run manifest, ledger and model cassette
tasks/             shipped task packages
```
