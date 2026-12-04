"""pytest plugin: record one final outcome per test node id.

Loaded with ``-p synora_report``. Writes JSON to the path in ``SYNORA_RESULTS``.
Setting ``SYNORA_SHUFFLE_SEED`` runs the collected tests in a seeded random order.
"""

from __future__ import annotations

import json
import os
import random

_outcomes: dict[str, str] = {}
_collection_errors: dict[str, str] = {}


def pytest_collection_modifyitems(session, config, items):
    seed = os.environ.get("SYNORA_SHUFFLE_SEED")
    if seed:
        random.Random(int(seed)).shuffle(items)


def pytest_collectreport(report):
    if report.failed:
        _collection_errors[report.nodeid] = str(report.longrepr)[-2000:]


def pytest_runtest_logreport(report):
    nodeid = report.nodeid
    if report.when == "call":
        if hasattr(report, "wasxfail"):
            _outcomes[nodeid] = "xpassed" if report.passed else "xfailed"
        else:
            _outcomes[nodeid] = report.outcome
    elif report.failed:
        _outcomes[nodeid] = "error"
    elif report.skipped and nodeid not in _outcomes:
        _outcomes[nodeid] = "xfailed" if hasattr(report, "wasxfail") else "skipped"


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("SYNORA_RESULTS")
    if not path:
        return
    payload = {
        "exitstatus": int(exitstatus),
        "outcomes": dict(sorted(_outcomes.items())),
        "collection_errors": _collection_errors,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
