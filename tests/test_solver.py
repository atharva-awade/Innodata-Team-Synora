import json

from synora.solver import Attempt, SolverRun, clause_heat, clause_test_names, read_attempts, tier_of


def _run(model, rewards, failing=None):
    failing = failing or [[] for _ in rewards]
    attempts = [Attempt(reward=r, failing_clauses=f) for r, f in zip(rewards, failing, strict=True)]
    return SolverRun(model=model, attempts=attempts, seconds=1.0, jobs_dir="")


def test_tiers_follow_which_model_solves_and_how_often():
    assert tier_of([_run("fast", [1, 1, 1]), _run("strong", [1, 1, 1])]) == "easy"
    assert tier_of([_run("fast", [0, 1, 0]), _run("strong", [1, 1, 0])]) == "medium"
    assert tier_of([_run("fast", [0, 0, 0]), _run("strong", [1, 1, 1])]) == "medium"
    assert tier_of([_run("fast", [0, 0, 0]), _run("strong", [1, 0, 0.5])]) == "hard"
    assert tier_of([_run("fast", [0, 0, 0]), _run("strong", [0.2, 0, 0])]) == "frontier"


def test_crashed_attempts_are_not_graded():
    crashed = [None]
    assert tier_of([_run("fast", crashed), _run("strong", crashed)]) == "unrated"
    assert tier_of([_run("fast", [1]), _run("strong", crashed)]) == "easy"
    assert tier_of([_run("fast", [0.4]), _run("strong", crashed)]) == "unrated"
    assert tier_of([_run("fast", [0.4, None]), _run("strong", [1.0])]) == "medium"


def test_clause_heat_flags_a_clause_every_attempt_misses():
    runs = [_run("fast", [0.5, 0.5], [["C2"], ["C1", "C2"]])]
    heat, review = clause_heat(runs, ["C1", "C2", "C3"])
    assert heat == {"C1": 0.5, "C2": 1.0, "C3": 0.0}
    assert review == ["C2"]
    assert clause_heat([_run("f", [0, 0], [["C1"], ["C1"]])], ["C1"])[1] == []


def test_read_attempts_maps_failing_tests_to_clauses(tmp_path):
    feature = tmp_path / "task" / "tests" / "feature"
    feature.mkdir(parents=True)
    (feature / "test_feature_x.py").write_text(
        "def test_c1_a():\n    pass\n\ndef test_c2_c3_b():\n    pass\n", encoding="utf-8"
    )
    clauses = clause_test_names(tmp_path / "task")
    assert clauses == {"C1": ["test_c1_a"], "C2": ["test_c2_c3_b"], "C3": ["test_c2_c3_b"]}

    trial = tmp_path / "jobs" / "job" / "trial"
    (trial / "verifier").mkdir(parents=True)
    (trial / "result.json").write_text(
        json.dumps({"trial_name": "t", "verifier_result": {"rewards": {"reward": 0.5}}})
    )
    (trial / "verifier" / "summary.json").write_text(
        json.dumps(
            {
                "failing_features": ["tests/test_feature_x.py::test_c2_c3_b[case]"],
                "failing_regressions": [],
            }
        )
    )
    (tmp_path / "jobs" / "job" / "result.json").write_text(json.dumps({"stats": {}}))
    [attempt] = read_attempts(tmp_path / "jobs", clauses)
    assert attempt.reward == 0.5
    assert attempt.failing_clauses == ["C2", "C3"]
