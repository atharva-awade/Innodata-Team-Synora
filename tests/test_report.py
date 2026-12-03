import json

from synora.forge import CandidateResult, Round, RunManifest
from synora.models import Clause, Contract, TaskBundle, TestFile
from synora.report import PLACEHOLDER, collect, render


def _write_run(runs, slug="percent-type", status="accepted", gate=""):
    run = runs / "r1"
    (run / "candidates").mkdir(parents=True, exist_ok=True)
    manifest = RunManifest(
        run_id="r1",
        target="pallets/click",
        base_commit="a" * 40,
        upstream_commit="b" * 40,
        models={"strong": "pro", "fast": "flash"},
        axes=["value-conversion"],
        created="2026-12-01T00:00:00+00:00",
    )
    (run / "manifest.json").write_text(manifest.model_dump_json())
    contract = Contract(
        slug=slug,
        title="Percent",
        axis="value-conversion",
        summary="s",
        clauses=[Clause(id="C1", text="t")],
    )
    bundle = TaskBundle(
        contract=contract,
        instruction="# Percent\n",
        patch="",
        feature_tests=[TestFile(name="test_feature_x.py", content="def test_c1_a(): pass\n")],
        fail_to_pass=["tests/test_feature_x.py::test_c1_a"],
    )
    result = CandidateResult(
        axis="value-conversion",
        slug=slug,
        title="Percent",
        status=status,
        gate=gate,
        reason="" if status == "accepted" else "already upstream",
        rounds=[Round(number=1, problems=[], actions=["accepted"])],
        bundle=bundle,
    )
    (run / "candidates" / f"{slug}.json").write_text(result.model_dump_json())
    events = [
        {
            "ts": "2026-12-01T00:00:01",
            "stage": "ideate",
            "kind": "chosen",
            "task": slug,
            "data": {},
        },
        {
            "ts": "2026-12-01T00:00:02",
            "stage": "ideate",
            "kind": "dropped",
            "task": "dup",
            "data": {},
        },
    ]
    (run / "ledger.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    (run / "summary.json").write_text(json.dumps({"usage": {"calls": 3, "cached": 1}}))


def test_collect_reads_runs_portfolio_and_funnel(tmp_path):
    runs, evidence = tmp_path / "runs", tmp_path / "evidence"
    _write_run(runs)
    evidence.mkdir()
    (evidence / "portfolio.json").write_text(
        json.dumps(
            {
                "chosen": ["percent-type"],
                "quality": {},
                "distance": {},
                "fingerprints": [],
                "min_distance": 0.0,
                "order": [],
            }
        )
    )
    data = collect(runs=runs, evidence=evidence)
    assert [t["slug"] for t in data["tasks"]] == ["percent-type"]
    assert data["tasks"][0]["id"] == "click-percent-type"
    assert data["candidates"] == []
    assert data["usage"] == {"calls": 3, "cached": 1}
    funnel = {row["stage"]: row["count"] for row in data["funnel"]}
    assert funnel["proposed"] == 2 and funnel["built"] == 1 and funnel["selected"] == 1
    assert funnel["absent upstream"] == 1


def test_rejected_candidates_stop_the_funnel_at_their_gate(tmp_path):
    runs = tmp_path / "runs"
    _write_run(runs, status="rejected", gate="strength")
    data = collect(runs=runs, evidence=tmp_path / "none")
    funnel = {row["stage"]: row["count"] for row in data["funnel"]}
    assert funnel["fail-to-pass and traceability"] == 1
    assert funnel["strength floor"] == 0
    assert data["candidates"][0]["gate"] == "strength"


def test_render_embeds_data_safely(tmp_path):
    template = tmp_path / "t.html"
    template.write_text(f"<script>window.__SYNORA__ = {PLACEHOLDER};</script>")
    html = render({"note": "</script><b>"}, template)
    assert "</script><b>" not in html
    assert '"note": "<\\/script><b>"' in html
