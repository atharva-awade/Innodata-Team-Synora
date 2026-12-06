<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0F1016,55:176EB8,100:DC8335&height=230&section=header&text=Taskwright&fontSize=78&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=A%20contract-first%20factory%20for%20verified%20Harbor%20coding%20tasks&descAlignY=62&descSize=18" width="100%"/>

<p>
  <img src="https://img.shields.io/badge/Innodata%20AI%20Hackathon-Track%201%20%C2%B7%20Coding%20Task%20Factory-DC8335?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Team%20Synora-Atharva%20Awade-0F1016?style=for-the-badge&logo=github&logoColor=white" />
  <a href="https://github.com/atharva-awade/Innodata-Team-Synora/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/atharva-awade/Innodata-Team-Synora/ci.yml?branch=main&style=for-the-badge&label=CI" /></a>
</p>

<p>
  <img src="https://img.shields.io/badge/Harbor%200.25-nop%200.0%20%C2%B7%20oracle%201.0-15803D?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Mutants%20caught-88%25%20(126%2F143)-176EB8?style=for-the-badge" />
  <img src="https://img.shields.io/badge/make%20judge-byte%20for%20byte-0F1016?style=for-the-badge" />
</p>

<p>
  <img src="https://img.shields.io/badge/Python%203.12-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Docker-network%20off-2496ED?style=flat-square&logo=docker&logoColor=white" />
  <img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" />
  <img src="https://img.shields.io/badge/Gemini-3.5%20%2F%203.1%20flash--lite-4285F4?style=flat-square&logo=google&logoColor=white" />
  <img src="https://img.shields.io/badge/React%20%C2%B7%20Vite%20%C2%B7%20Tailwind-20232A?style=flat-square&logo=react&logoColor=61DAFB" />
  <img src="https://img.shields.io/badge/pallets%2Fclick-8.5.1%20%C2%B7%20cf19179-6B7280?style=flat-square" />
  <img src="https://img.shields.io/badge/Model%20cost-%E2%82%B90%20free%20tier-6B7280?style=flat-square" />
</p>

<br/>

> ### A single prompt can write a coding task. Nothing in it proves the tests would catch a wrong answer.
> Taskwright reads [pallets/click](https://github.com/pallets/click) at release 8.5.1 and keeps producing realistic **feature-development** tasks in the [Harbor](https://harborframework.com) 0.25 format. For every idea it writes a **contract** first; then three authors who never see each other's work write the instruction, the hidden tests and the reference patch. A task ships only when it **fails on the untouched code, passes with the patch, and its tests reject deliberately broken versions of that patch**. Every model call is recorded, so `make judge` rebuilds every shipped task **byte for byte, offline, with no API key**.

<br/>

<img src="docs/screenshots/portfolio.png" width="100%" alt="Taskwright control room: five shipped tasks with mutants caught, decoys, patch coverage, Harbor scores and difficulty tier"/>

</div>

---

## Table of Contents

- [The Problem](#the-problem)
- [What We Built](#what-we-built)
- [The Five Shipped Tasks](#the-five-shipped-tasks)
- [Run It](#run-it)
- [A Guided Tour](#a-guided-tour)
- [How a Task Is Made](#how-a-task-is-made)
- [Nine Gates](#nine-gates)
- [Measured Results](#measured-results)
- [Model Policy](#model-policy)
- [Architecture](#architecture)
- [Novelties and Guardrails](#novelties-and-guardrails)
- [Edge Cases Caught and Fixed](#edge-cases-caught-and-fixed)
- [Limits, Stated Plainly](#limits-stated-plainly)
- [How the Submission Meets the Participant Guide](#how-the-submission-meets-the-participant-guide)
- [Project Structure](#project-structure)
- [Team](#team)

---

## The Problem

A task generator can be wired up in an afternoon: show a model the repository, ask for a feature, a description and some tests. It demos well, and fails the moment the tasks are used to grade a coding agent:

| Failure mode | Why naive generation breaks |
|---|---|
| **Tests written next to the answer** | The model writes tests that check its own patch, line by line, instead of the behaviour the instruction promised |
| **Tests that catch nothing** | A test suite can pass the reference patch and also pass a patch that is subtly wrong; nobody measures it |
| **Hidden requirements** | Tests assert names, messages or defaults the instruction never mentions, so a correct agent still fails |
| **Feature already exists** | The "new" feature is already in click, or already on its main branch, so the task measures nothing |
| **Broken regression baseline** | Upstream tests that never passed in the image make every reward 0.0 for reasons unrelated to the agent |
| **Unrepeatable output** | Sampling changes every run, so judges cannot rebuild what was submitted |
| **Near-duplicates** | Five tasks that rename the same option are one task five times |

So the design question was not *"which prompt writes a better task?"*, it was:

> What separation makes every task provably gradeable, and every claim about it checkable by someone else?

**One contract, three authors kept apart, and proof before shipping.** The test author never sees the patch; the implementer never sees the tests. When they disagree, a referee decides which side broke the contract and only that side revises.

---

## What We Built

An end-to-end task factory, run as one Python package with Docker doing every execution:

```
Repository map ──▶ Ideas per axis ──▶ Contract C1..Cn ──┬─▶ Instruction      (the agent's only view)
  click 8.5.1        8 behaviour axes   interface, examples ├─▶ Hidden tests     (never see the patch)
                                                           └─▶ Reference patch  (never sees the tests)
                                                                   │
       ┌───────────────────────────────────────────────────────────┘
       ▼
  Gates: fail→pass · traceability · mutants + decoys · review · order · upstream ──▶ Harbor lint, nop, oracle ──▶ Pick five
       ▲                         │
       └── referee routes each failure to the author at fault (bounded repair rounds)
```

- **Contract-first authoring.** Every feature becomes numbered clauses with an interface and examples. Instruction, tests and patch are written from the same contract, by separate authors.
- **Proof by mutation.** In a lab image, AST mutants of the patch's own lines and one *decoy* implementation per clause (wrong in exactly one way) must be rejected by the tests.
- **Maintainer review.** A separate reviewer reads the instruction, the current source and the patch, never the tests, and decides whether a click maintainer would merge it.
- **Upstream absence.** The feature tests must also fail on click's newest `main`, so the feature does not already exist.
- **Portfolio of five.** Accepted tasks are fingerprinted by the symbols and tests they touch; a greedy max-min pick keeps the five far apart.
- **Record and replay.** Every model call is stored under a hash of the full request. A run replays with zero model traffic, and `make judge` checks the rebuilt `tasks/` against the committed copy.
- **Control room.** One self-contained HTML page shows every gate result for every candidate, shipped or rejected, and streams live while a run is going.

---

## The Five Shipped Tasks

| Task | Axis | Mutants caught | Decoys caught | Strict bar | Blind solver (flash-lite 3.1 / 3.5) |
|---|---|---|---|---|---|
| [click-datetime-timezone-conversion](tasks/click-datetime-timezone-conversion) | value conversion | **22 / 22** | 5 / 6 | ✅ | 🔥 frontier (0.0 / 0.0) |
| [click-custom-confirm-labels](tasks/click-custom-confirm-labels) | terminal UI | **43 / 52** | 5 / 6 | ✅ | easy (1.0 / 1.0) |
| [click-dynamic-envvar-name-hook](tasks/click-dynamic-envvar-name-hook) | context defaults | **18 / 20** | 5 / 5 | ✅ | easy (1.0 / 1.0) |
| [click-range-step-constraint](tasks/click-range-step-constraint) | value conversion | **24 / 27** | 4 / 5 | ✅ | easy (1.0 / 1.0) |
| [click-result-assertion-helpers](tasks/click-result-assertion-helpers) | testing utilities | **19 / 25** | 5 / 6 | mutants 79% | easy (1.0 / 1.0) |

Every task scores **0.0** with Harbor's `nop` agent and **1.0** with `oracle`, and passed the maintainer review. They came from recorded runs `r1` to `r3` (40 candidates, 15 accepted) and `r6` (8 candidates, 1 accepted, under the strict bar). The two harder runs `r4` and `r5` (16 candidates) accepted none; see [Limits](#limits-stated-plainly). The solver column is one attempt per model on a free-tier key: a first signal, not a measured rate.

---

## Run It

Requirements: **Docker, Python 3.12+, git.** Node 22 only to rebuild the UI.

```bash
git clone https://github.com/atharva-awade/Innodata-Team-Synora.git
cd Innodata-Team-Synora

make install      # local virtualenv with synora, harbor==0.25.0 and google-genai
make test         # unit tests for the pipeline itself
make baseline     # build the click 8.5.1 image and lock its passing tests
make selfcheck    # fixture task through the execution gate, harbor lint, nop and oracle
```

**Judge mode: everything, no key, no model traffic.**

```bash
make judge
```

Builds one container with Python, Harbor and the Docker CLI, shares the host's Docker socket, and runs: baseline lock, every recorded run replayed through every gate, the maintainer reviews replayed, selection, the Harbor matrix on the shipped tasks, and the report. It ends by checking that `tasks/` came out **byte for byte** the same as the committed copy.

**Generate new tasks** (needs `GEMINI_API_KEY`):

```bash
synora forge --run-id r7 --per-axis 2                 # two candidates on each of the eight axes
synora forge --run-id r8 --axis help-output           # more, on chosen axes
synora forge --run-id r9 --ambition hard              # cross-module features, 6 to 9 clauses
synora review --run-id r7                             # maintainer review of every accepted task
synora select --run-id r1 --run-id r7                 # pick five, copy to tasks/, rerun nop and oracle
synora solve                                          # blind solver and difficulty tiers
synora report                                         # report/index.html
synora forge --run-id r1 --replay                     # replay a recorded run offline
```

A new run never proposes a feature an earlier run already tried: the run manifest records them, together with the axes, candidates per axis, models, thinking levels and quality bar, so a replay rebuilds exactly the same run.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(unset)* | Live runs, reviews and the blind solver. Replays and `make judge` need none |
| `SYNORA_MODEL_STRONG` | `gemini-3.5-flash-lite` when listed | Contracts, tests, implementations, triage, maintainer review |
| `SYNORA_MODEL_FAST` | `gemini-3.1-flash-lite` when listed | Feature background, referee, decoys |
| `SYNORA_THINKING_STRONG` / `_FAST` | `high` / unset | Thinking level per tier |
| `SYNORA_OVERLOAD_PATIENCE` | `1800` | Seconds to wait out a model at capacity (503) before counting a failed attempt |
| `SYNORA_WAIT_FOR_QUOTA` | unset | `1` sleeps through a daily quota until midnight Pacific instead of failing the candidate |
| `SYNORA_GEMINI_CLI_VERSION` | `0.45.3` | Gemini CLI used by the blind solver |
| `SYNORA_BUILD_PROXY` / `SYNORA_BUILD_CA_BUNDLE` | unset | Build behind a TLS-inspecting proxy (see below) |

<details>
<summary><b>Building behind a TLS-inspecting proxy</b></summary>

<br/>

Set `SYNORA_BUILD_PROXY` (the proxy URL) and `SYNORA_BUILD_CA_BUNDLE` (a PEM bundle that includes the proxy's CA). Taskwright then builds a local twin of the environment image with the CA bundle added after `FROM` and the proxy passed as build arguments (so it never stays in the image), and points Harbor at it as a prebuilt image. Shipped task packages always keep the canonical Dockerfile.

</details>

---

## A Guided Tour

`report/index.html` is a single self-contained page: open it from disk. While a run is going, `synora serve` serves the same page and streams the ledger into it.

### 1 · Factory: from proposal to shipped task

The gate funnel across every run, and the model use behind it: live calls, calls answered from the cassette, input, output and thinking tokens, and the bar each run was built under.

<p align="center">
  <img src="docs/screenshots/factory.png" width="100%" alt="Factory view: gate funnel from 69 proposed to 5 selected, and model use across six runs"/>
</p>

### 2 · One task, opened up

The instruction exactly as the agent receives it, the maintainer review, the starting point, and tabs for clauses and tests, the kill matrix, the patch and the Harbor proof. Each row of the kill matrix is a broken implementation; a filled cell means that test failed on it.

<p align="center">
  <img src="docs/screenshots/task.png" width="49%" alt="Task view: instruction as the agent receives it, with the maintainer review panel"/>
  <img src="docs/screenshots/kill-matrix.png" width="49%" alt="Kill matrix: mutants and clause decoys against every feature and guard test"/>
</p>

### 3 · Evidence, and on the go

Where every artifact lives: the Harbor validation matrix, the baseline lock, and the commands that reproduce a run. The same page works at phone width.

<p align="center">
  <img src="docs/screenshots/evidence.png" width="72%" alt="Evidence view: validation matrix with lint, nop and oracle per task, and the baseline lock"/>
  <img src="docs/screenshots/mobile.png" width="25%" alt="Control room at phone width"/>
</p>

---

## How a Task Is Made

| # | Stage | Where it lives | What it does |
|---|---|---|---|
| 1 | **Cartographer** | `synora/cartography.py` | Maps click's modules, exports, extension points and tests; groups them into eight behaviour axes |
| 2 | **Ideation** | `synora/authoring/` | Proposes features per axis that click does not have, never repeating an earlier run's ideas |
| 3 | **Contract** | `synora/authoring/` | Numbered clauses C1..Cn, the new interface, and examples |
| 4 | **Instruction** | `synora/authoring/` | The feature request the agent sees, with the background a real issue would carry |
| 5 | **Tests** | `synora/authoring/` | One feature test per clause plus guard tests for the behaviour next to it; never sees the patch |
| 6 | **Patch** | `synora/authoring/` | Search-and-replace edits to click's source; never sees the tests |
| 7 | **Referee** | `synora/forge.py` | Decides whether the test or the implementation disagrees with the contract and routes the failure to that side only |
| 8 | **Gates** | `synora/gates/` | Execution, traceability, strength lab, order, upstream absence |
| 9 | **Maintainer review** | `synora/review.py` | Premise true today? Default behaviour unchanged? Would a maintainer merge it? |
| 10 | **Packager and Harbor** | `synora/harbor/` | Writes the Harbor package, runs `harbor lint`, `nop` and `oracle` |
| 11 | **Portfolio** | `synora/portfolio.py` | Fingerprints and greedy max-min selection of five |

Two repairs happen without spending a round. A guard test that already fails on the unmodified library guessed wrong about existing behaviour, so it is dropped from the package. A clause whose tests pass on the unmodified library two rounds running describes behaviour click already has, so it is retired to the instruction's "Out of scope" list as "Unchanged: ..." instead of exhausting the repair budget.

### Grading inside a task

`tests/test.sh` runs `tests/grade.py` in a separate verifier container that starts from the pristine image. Only the agent's `src/` tree is copied in, so the upstream tests and their configuration are always the ones from the base commit.

- Any `pass_to_pass` test that does not pass: reward **0.0**.
- Otherwise: the share of `fail_to_pass` tests that pass.

`/logs/verifier/reward.json` carries the reward; `summary.json` next to it lists the failing tests.

---

## Nine Gates

| Gate | What it proves |
|---|---|
| **Baseline lock** | The base commit builds in Docker and its suite passes on three runs, in file order and shuffled, with networking off. Only tests that pass every time become regression tests |
| **Execution** | Feature tests fail at base and pass with the patch. Guard tests pass both ways. Every locked test still passes |
| **Traceability** | Every clause has a test named after it, every test names a clause, and every new public name or asserted message a test relies on appears in the instruction or already exists in the library |
| **Strength** | In a lab image with the patch applied: which added lines the feature tests execute, and a kill matrix over AST mutants of the patch plus one decoy per clause. A model triages survivors as equivalent, outside the contract, or a real gap; gaps go back to the test author as behaviour hints that never quote code |
| **Maintainer review** | A reviewer that never sees the tests. A false premise rejects the task; the other two questions send notes back to the implementer (twice at most) |
| **Order** | The full suite runs again with the patch under two shuffle seeds |
| **Upstream absence** | The feature tests also fail on the newest commit of click's `main` |
| **Harbor** | `harbor lint --select ALL` is clean, `nop` scores 0.0, `oracle` scores 1.0 |
| **Blind solver** | Harbor's own `gemini-cli` agent attempts each shipped task; the pattern of solves sets a difficulty tier, and a clause every attempt misses is flagged for wording review |

### The quality bar

Each run records the bar it was built under in `runs/<id>/manifest.json`. Runs r1 to r3 used the first bar (tests must kill 60% of in-contract mutants). New runs use a stricter one:

| Check | New runs |
|---|---|
| In-contract mutants the tests kill | **80%** |
| Added patch lines the feature tests execute | **80%** |
| Clause decoys the tests reject | **80%** |
| Added library lines, not counting blanks and comments | **at least 20** |

While a candidate is below the bar, its test author gets a second hardening revision with the surviving mutants and decoys described as behaviour. Selection ranks tasks that meet the strictest bar among the runs in play first, then the other clean tasks, then any the maintainer review flagged.

---

## Measured Results

Every number below is read from the evidence files in this repository and reproduced by `make judge`.

| Check | Measured result | Scope and notes |
|---|---|---|
| **Harbor validation matrix** | **10 / 10** | `nop` 0.0 and `oracle` 1.0 on all five tasks; job logs in `evidence/harbor/` |
| **Mutants caught** | **88% (126 / 143)** | In-contract AST mutants across the five shipped tasks |
| **Decoys caught** | **24 / 28** | Plausible wrong implementations, one per clause |
| **Regression tests per task** | **2,434** | Every upstream test that passed three times at the base commit, file order and two shuffles |
| **Absent upstream** | **5 / 5** | Feature tests fail on click `main` at `08b803c` |
| **Funnel, all six runs** | **69 → 63 → 16 → 5** | Ideas proposed → candidates built → accepted → shipped |
| **Byte-for-byte rebuild** | **pass** | `make judge` reproduced `tasks/` exactly from the cassettes |
| **Model spend** | **₹0** | 770 live calls, about 19.5M tokens including thinking, on a free-tier key |

<p align="center">
  <img src="https://img.shields.io/badge/proposed-69-B9D3EC?style=flat-square" />
  <img src="https://img.shields.io/badge/built-63-8DB6DE?style=flat-square" />
  <img src="https://img.shields.io/badge/contract-49-5C9AD2?style=flat-square" />
  <img src="https://img.shields.io/badge/fail--to--pass-18-3A84C6?style=flat-square" />
  <img src="https://img.shields.io/badge/review-14-176EB8?style=flat-square" />
  <img src="https://img.shields.io/badge/strength-12-125A97?style=flat-square" />
  <img src="https://img.shields.io/badge/shipped-5-DC8335?style=flat-square" />
</p>

---

## Model Policy

**The models write; deterministic code decides.** No model output is trusted on its word: every claim a model makes becomes a test run, a mutant, a decoy or a Harbor job.

| Role | Model | Why |
|---|---|---|
| Contracts, tests, implementations, triage, maintainer review | `gemini-3.5-flash-lite` (thinking high) | Strongest model with free-tier quota |
| Feature background, referee, decoys | `gemini-3.1-flash-lite` | Fast tier for short, frequent calls |
| Blind solver | Harbor `gemini-cli` agent, Gemini CLI 0.45.3 | Later releases give up on retry waits over 30 s, which a free-tier key hits within a minute |

On a free-tier key, Pro models have no quota and full Flash models allow about 20 requests a day. The client is built for that: it talks to the `v1beta` endpoint (preview models and JSON-schema output live there), retries rate limits and dropped connections with the server's own `retryDelay` hint, waits out a model at capacity, and can sleep through a daily quota. Solver attempts run one at a time per model, and an attempt whose agent died talking to the model API is kept as evidence but not graded.

---

## Architecture

```mermaid
flowchart LR
  subgraph In["Inputs"]
    REPO["pallets/click 8.5.1<br/>cf19179 · BSD-3-Clause"]
    GEM["Gemini flash-lite<br/>3.5 strong · 3.1 fast"]
    SPEC["Harbor 0.25<br/>task format"]
  end

  subgraph Core["Taskwright core"]
    MAP["Cartographer<br/>repo map · 8 axes"]
    AUTH["Authors<br/>contract · instruction · tests · patch"]
    REF["Referee<br/>routes failures"]
    GATE["Gate engine<br/>Docker · network off"]
    LAB["Strength lab<br/>coverage · mutants · decoys"]
    REV["Maintainer review<br/>never sees tests"]
    PORT["Portfolio<br/>max-min of five"]
  end

  subgraph Out["Outputs"]
    TASKS["tasks/<br/>5 Harbor packages"]
    EVID["evidence/<br/>logs · gate results · kill matrices"]
    ROOM["report/index.html<br/>control room"]
  end

  CAS[("Cassette<br/>every call keyed by request hash")]

  REPO --> MAP --> AUTH --> GATE --> LAB --> REV --> PORT --> TASKS
  GATE -- failure --> REF --> AUTH
  GEM <--> CAS <--> AUTH
  SPEC --> TASKS
  GATE --> EVID
  PORT --> ROOM
  EVID --> ROOM
```

---

## Novelties and Guardrails

| Idea | How it works |
|---|---|
| **Authors kept apart** | The test author never sees the patch and the implementer never sees the tests; both work from one contract |
| **Referee, not retry** | A failing check goes only to the side that broke the contract, so a correct side is never rewritten to match a wrong one |
| **Decoy per clause** | A plausible implementation wrong in exactly one clause must be rejected by that clause's tests |
| **Mutant triage** | Surviving mutants are ruled equivalent, outside the contract, or a real gap; only gaps go back, as behaviour hints that never quote code |
| **Review without tests** | The maintainer reviewer sees instruction, source and patch, so it judges the feature, not whether tests pass |
| **Stale-clause retirement** | A clause that passes on unmodified click twice is moved to "Out of scope" instead of burning the repair budget |
| **Repeat guard** | Identical repair feedback is marked as a repeat, and unmatched search text is quoted back, so a deterministic model cannot loop on the same failed answer |
| **Byte-for-byte replay** | The cassette makes every run a pure function of its recordings; `make judge` proves it |

---

## Edge Cases Caught and Fixed

- **Pager tests that never passed.** click's own pager tests call `less`, which the Python base image lacks, so 24 upstream tests failed at the base commit. The environment now installs it and the baseline lock passes in full: 2,434 tests, none failing.
- **Replays broken by an image change.** pytest's closing count line ("1 failed, 2445 passed …") moved once those tests started passing, which changed a failure excerpt and missed the recording. Failure excerpts now stop before it, and replay tolerates a recording that differs only in that line.
- **A model at capacity.** Gemini's "high demand" 503s cost four candidates in one run. The client now waits them out for up to 30 minutes before counting an attempt as failed.
- **A deterministic repair loop.** When an edit's search text matched nothing, the next round sent the identical request and got the identical answer back from the cassette, five times in one second. New runs quote the unmatched text back and mark repeats.
- **Guards that guessed wrong.** A guard test that fails on unmodified click describes behaviour that does not exist; it is dropped rather than blamed on the patch.

---

## Limits, Stated Plainly

- **Harder features need a stronger model.** Runs `r4` and `r5` asked for cross-module features (`--ambition hard`) under the strict bar and accepted none of 16: five had working patches under the 20-line floor, seven ran out of repair rounds, and four were lost to model overload before the client learned to wait. They stay in `runs/` as evidence.
- **Free-tier quota bounds a run.** `r6` stopped at the daily quota after seven candidates; `SYNORA_WAIT_FOR_QUOTA=1` trades that for wall-clock time.
- **Two tasks share an axis.** The timezone and range-step tasks are both value conversion. They touch different symbols and tests (portfolio distance 0.71), but not different axes.
- **Solver tiers are a first signal.** One attempt per model per task on a free-tier key.

---

## How the Submission Meets the Participant Guide

| Requirement | Where it is met |
|---|---|
| One of the three starter repositories, at a real stable commit | pallets/click at the 8.5.1 release tag, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, recorded as `base_commit` in every `task.toml` |
| The repository builds and its suite passes at that commit | `make baseline`: the full suite passes three times with networking off; `evidence/baseline/` keeps the lock |
| Tasks start from the unmodified commit | `environment/Dockerfile` fetches that commit and fails the build if `HEAD` differs; the agent sees no patch and no hidden tests |
| Feature work, not bug fixes, and not already upstream | Ideation asks for new behaviour per axis; the upstream gate checks the feature tests also fail on click's newest `main` |
| Five substantively different tasks | Chosen by max-min distance over the symbols and tests each patch touches (`evidence/portfolio.json`) |
| Package layout | `instruction.md`, `solution/` (patch and `solve.sh`), `tests/` (feature and guard tests, `fail_to_pass.json`, `pass_to_pass.json`, `test.sh`), `environment/Dockerfile`, `task.toml` |
| Harbor 0.25 `nop` 0.0, `oracle` 1.0 | On every shipped task; logs in `evidence/harbor/` |
| Reward rule | `tests/grade.py`: any failing regression test gives 0.0, otherwise the share of passing feature tests |
| No external network or credentials in tests | The verifier runs with `network_mode = "no-network"` |
| Validation evidence and mutation testing | Kill matrices, decoys, coverage and every gate result per candidate in `evidence/` and `report/index.html`, including rejected candidates |
| Manual fixes | **None.** Every shipped file is written by the pipeline; `make judge` checks it byte for byte |
| Models and tools declared | [Model Policy](#model-policy) |

---

## Project Structure

```
synora/
  forge.py         the factory loop: authors, gates, repair rounds, quality bar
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
docs/screenshots/  real control room captures used in this README
evidence/          baseline lock, repository map, Harbor job logs, gate results
runs/              per-run manifest, ledger and model cassette (r1 to r6)
tasks/             shipped task packages
```

The factory is called Taskwright; its command and Python package keep the team's name, `synora`.

---

## Team

Built by **Team Synora** for the **Innodata AI Hackathon 2026**, Track 1: Coding Task Factory.

<div align="center">

<br/>

**Atharva Awade** · Team Leader

<br/>

**One contract. Three authors kept apart. Nothing ships without proof.**

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:DC8335,45:176EB8,100:0F1016&height=110&section=footer" width="100%"/>

</div>
