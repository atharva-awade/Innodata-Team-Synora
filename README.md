# Synora

Synora is a contract-first factory for feature-development tasks. It reads
[pallets/click](https://github.com/pallets/click) at release 8.5.1 and produces
task packages in the [Harbor](https://harborframework.com) 0.25 format. Each
package is validated by Harbor itself (the untouched repository scores 0.0, the
reference implementation scores 1.0) and by gates that check whether its tests
would notice a wrong implementation.

Built for Track 1 (Coding Task Factory) of the Innodata AI Hackathon by Team Synora.

## The five shipped tasks

| Task | Axis | Mutants caught | Decoys caught | Blind solver (flash-lite 3.1 / 3.5) |
| --- | --- | --- | --- | --- |
| [click-configurable-argument-help-heading](tasks/click-configurable-argument-help-heading) | help output | 1 of 1 | 5 of 5 | easy (1.0 / 1.0) |
| [click-range-step-constraint](tasks/click-range-step-constraint) | value conversion | 24 of 27 | 4 of 5 | easy (1.0 / 1.0) |
| [click-result-assertion-helpers](tasks/click-result-assertion-helpers) | testing utilities | 19 of 25 | 5 of 6 | easy (1.0 / 1.0) |
| [click-custom-confirm-labels](tasks/click-custom-confirm-labels) | terminal UI | 43 of 52 | 5 of 6 | easy (1.0 / 1.0) |
| [click-case-insensitive-shell-completion](tasks/click-case-insensitive-shell-completion) | shell completion | 28 of 38 | 5 of 5 | medium (0.4 / 1.0) |

Each scores 0.0 with Harbor's `nop` agent and 1.0 with `oracle`, and passed the
maintainer review. They came from three recorded runs (`runs/r1`, `r2`, `r3`: 40
candidates, 15 accepted); `report/index.html` shows every gate result, including
the rejected candidates. The solver column is one attempt per model on a free-tier
key, so read it as a first signal, not a measured rate.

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
   maintainer review ─► design notes back to the implementer
                      ▼
   package ─► harbor lint, nop, oracle ─► portfolio selection
```

The instruction, the hidden tests and the reference patch are written from one
contract by separate authors. When a feature test fails, a referee decides
whether the test or the implementation disagrees with the contract and sends the
failure to that side only. Every model call is stored in a cassette keyed by the
full request, so a run can be replayed offline.

Two repairs happen without spending a round. A guard test that already fails on
the unmodified library guessed wrong about existing behaviour, so it is dropped
from the package. A clause whose tests pass on the unmodified library two rounds
running describes behaviour click already has, so it is retired to the
instruction's "Out of scope" list as "Unchanged: ..." instead of exhausting the
repair budget.

### Gates

| Gate | What it proves |
| --- | --- |
| Baseline lock | The base commit builds in Docker and its suite passes on three runs, in file order and shuffled, with networking off. Only tests that pass every time become regression tests. |
| Execution | Feature tests fail at base and pass with the patch. Guard tests (existing behaviour next to the feature) pass both ways. Every locked test still passes. |
| Traceability | Every clause has a test named after it, every test names a clause, and every new public name or asserted message a test relies on appears in the instruction or already exists in the library. |
| Strength | In a lab image with the patch applied: which added lines the feature tests execute, and a kill matrix over AST mutants of the patch's own lines plus one decoy implementation per clause that breaks only that clause. A model triages surviving mutants as equivalent, outside the contract, or a real gap; gaps go back to the test author as behaviour hints that never quote code. |
| Maintainer review | A separate reviewer reads the instruction, the current source of everything the patch touches, and the patch, but never the tests. It answers three questions: is the instruction's premise true of the library today, does code that ignores the new interface behave exactly as before, and would a maintainer merge the reference patch. A false premise rejects the task. The other two send the reviewer's notes to the implementer (twice at most). |
| Order | The full suite runs again with the patch under two shuffle seeds. |
| Upstream absence | The feature tests also fail on the newest commit of click's main branch, so the feature does not already exist. |
| Harbor | `harbor lint --select ALL` is clean, `nop` scores 0.0, `oracle` scores 1.0. |
| Blind solver | Harbor's own `gemini-cli` agent attempts each shipped task k times per model. The pattern of solves sets a difficulty tier, and a clause that every attempt misses is flagged for wording review. |

### The quality bar

Each run records the bar it was built under in `runs/<id>/manifest.json`. Runs r1
to r3 used the first one: reject a candidate whose tests kill fewer than 60% of
the mutants the contract says they should catch. New runs use a stricter bar:

| Check | New runs |
| --- | --- |
| In-contract mutants the tests kill | 80% |
| Added patch lines the feature tests execute | 80% |
| Clause decoys the tests reject | 80% |
| Added library lines, not counting blanks and comments | at least 20, checked when the execution gate first passes |

While a candidate is below the bar, its test author gets a second hardening
revision with the surviving mutants and decoys described as behaviour.
`synora forge --ambition hard` (or `make forge AMBITION=hard`) also asks for
features that change how two or more modules work together: 60 to 200 changed
lines and 6 to 9 clauses, at least two of which pin interactions with existing
options and one an exact error path. Recorded manifests carry no bar, so their
replays apply the first bar and send the original prompts.

### Choosing five

Accepted tasks are fingerprinted by what they touch, not what they are called:
behaviour axis, the library symbols the patch lands in, the existing tests that
exercise those symbols, and clause vocabulary. Selection is greedy max-min: the
highest-quality task first, then repeatedly the task farthest from everything
already chosen. The distance matrix and the order are kept in
`evidence/portfolio.json`.

Tasks the maintainer review flagged are placed only after every clean task. Runs
made before the review joined the loop are reviewed afterwards with
`synora review`, from the same prompt and through the same cassette.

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
synora forge --run-id r2 --axis help-output --axis terminal-ui   # more, on chosen axes
synora review --run-id r1 --run-id r2   # maintainer review of every accepted task
synora select --run-id r1 --run-id r2   # pick five, copy them to tasks/, rerun nop and oracle
synora solve                            # blind solver and difficulty tiers
synora report                           # report/index.html
```

A new run never proposes a feature an earlier run already tried: the run manifest
records them, together with the axes, candidates per axis, models and thinking
levels, so a replay rebuilds exactly the same run.

### Models

Two tiers, resolved from the models the key can reach and recorded in each run's
manifest. The strong tier writes contracts, tests, implementations, triage and the
maintainer review; the fast tier writes the feature-request background, referees
failures and writes decoys. Pin them with `SYNORA_MODEL_STRONG` and
`SYNORA_MODEL_FAST`; `SYNORA_THINKING_STRONG` (default `high`) and
`SYNORA_THINKING_FAST` set the thinking level per tier.

The shipped runs used `gemini-3.5-flash-lite` (strong, thinking high) and
`gemini-3.1-flash-lite` (fast) on a free-tier key, where Pro models have no quota
and full Flash models allow about 20 requests a day. The client is built for that:
it talks to the `v1beta` endpoint (preview models and JSON-schema output live
there), retries rate limits, overloads and dropped connections with the server's
own `retryDelay` hint, and with `SYNORA_WAIT_FOR_QUOTA=1` sleeps through a daily
quota until it resets at midnight Pacific instead of failing the candidate.

The blind solver installs Gemini CLI 0.45.3 in the task container
(`SYNORA_GEMINI_CLI_VERSION` overrides it). Later releases give up whenever the
server asks for a wait longer than 30 seconds, which a free-tier key's per-minute
token limit does within the first minute of an attempt; 0.45.3 waits for the
server's own retry delay. Attempts run one at a time per model and the two models
run side by side, since each model has its own limits. An attempt whose agent
died talking to the model API is kept as evidence but not graded.

Replay a recorded run with no key and no model traffic:

```bash
synora forge --run-id r1 --replay
```

### Judge mode

```bash
make judge
```

Builds one container with Python, Harbor and the Docker CLI, shares the host's
Docker socket, and runs: baseline lock, every recorded run replayed through every
gate, the maintainer reviews replayed, selection, the Harbor matrix on the shipped
tasks, and the report. No model key is needed. It ends
by checking that `tasks/` came out byte for byte the same as the committed copy.

### Control room

`report/index.html` is a single self-contained page: open it from disk. While a
run is going, `synora serve` serves the same page and streams the ledger into it.

### Building behind a TLS-inspecting proxy

If the machine reaches the internet only through such a proxy, set
`SYNORA_BUILD_PROXY` (the proxy URL) and `SYNORA_BUILD_CA_BUNDLE` (a PEM bundle
that includes the proxy's CA). Synora then builds a local twin of the
environment image with the CA bundle added after `FROM` and the proxy passed as
build arguments (so it never stays in the image), and points Harbor at it as a
prebuilt image. Shipped task packages always keep the canonical Dockerfile.

## Layout

```
synora/
  forge.py         the factory loop: authors, gates, repair rounds
  authoring/       contract, instruction, test, patch, referee, decoy and triage authors
  gates/           execution, traceability, mutation, strength (lab runner), upstream
  harbor/          packager, image builder, validator, in-task grading assets
  review.py        maintainer review of a finished run's accepted tasks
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
