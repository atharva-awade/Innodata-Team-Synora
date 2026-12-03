# Synora

Synora is a contract-first factory for feature-development tasks. It reads
[pallets/click](https://github.com/pallets/click) at release 8.5.1 and produces
task packages in the [Harbor](https://harborframework.com) 0.25 format, each one
validated by Harbor itself: the untouched repository scores 0.0 and the
reference implementation scores 1.0.

Built for Track 1 (Coding Task Factory) of the Innodata AI Hackathon by Team Synora.

## How a task is made

Every task starts as a behavioural contract: numbered clauses, the exact public
interface, and worked examples. The instruction, the hidden tests and the
reference patch are written from that contract by separate authors that cannot
see each other's output. Gates then check that the three agree.

| Stage | What it proves |
| --- | --- |
| Baseline lock | The base commit builds in Docker and its suite passes on three runs, in file order and shuffled, with networking off |
| Execution gate | Feature tests fail at the base commit and pass with the patch; every locked test still passes |
| Harbor validation | `harbor lint --select ALL` is clean, `nop` scores 0.0, `oracle` scores 1.0 |

More gates (clause decoys, diff-scoped mutation testing, two-way spec and test
traceability, a blind solver) land as the build progresses.

## Grading inside the task

`tests/test.sh` runs `tests/grade.py` in a separate verifier container that
starts from the pristine image. Only the agent's `src/` tree is copied in, so the
upstream tests and their configuration are always the ones from the base commit.

- Any `pass_to_pass` test that does not pass: reward 0.0.
- Otherwise: the share of `fail_to_pass` tests that pass.

`/logs/verifier/reward.json` carries the reward plus the counts behind it.

## Quick start

Requirements: Docker, Python 3.12+, git.

```bash
make install      # local virtualenv with synora and harbor==0.25.0
make test         # unit tests for the pipeline itself
make baseline     # build the click 8.5.1 image and lock its passing tests
make selfcheck    # fixture task through the execution gate, harbor lint, nop and oracle
```

### Building behind a TLS-inspecting proxy

If the machine reaches the internet only through such a proxy, set
`SYNORA_BUILD_PROXY` (the proxy URL) and `SYNORA_BUILD_CA_BUNDLE` (a PEM bundle
that includes the proxy's CA). Synora then builds a local twin of the
environment image with the proxy settings added after `FROM`, and points Harbor
at it as a prebuilt image. Shipped task packages always keep the canonical
Dockerfile.

## Layout

```
synora/            pipeline source
  baseline.py      baseline lock
  gates/           execution gate (more gates to come)
  harbor/          packager, image builder, validator, in-task grading assets
tests/             unit tests and fixtures for the pipeline
evidence/          baseline lock, Harbor job logs, event ledger
tasks/             generated task packages
```

## Status

Phase 0 is complete: baseline locked (2,410 tests stable across three runs, none
flaky) and the fixture task passes the full Harbor validation matrix.
