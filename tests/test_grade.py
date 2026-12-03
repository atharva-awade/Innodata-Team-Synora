from synora.harbor.assets.grade import score

F2P = ["tests/test_feature_x.py::test_a", "tests/test_feature_x.py::test_b"]
P2P = ["tests/test_basic.py::test_one", "tests/test_basic.py::test_two"]


def outcomes(**overrides):
    base = {t: "passed" for t in F2P + P2P}
    base.update(overrides)
    return base


def test_all_green_scores_one():
    assert score(outcomes(), F2P, P2P)["reward"] == 1.0


def test_untouched_repo_scores_zero():
    result = score({t: "passed" for t in P2P}, F2P, P2P)
    assert result["reward"] == 0.0
    assert result["regressions_failed"] == 0
    assert result["feature_passed"] == 0


def test_partial_feature_credit():
    result = score(outcomes(**{F2P[1]: "failed"}), F2P, P2P)
    assert result["reward"] == 0.5


def test_any_regression_zeroes_the_reward():
    result = score(outcomes(**{P2P[0]: "error"}), F2P, P2P)
    assert result["reward"] == 0.0
    assert result["failing_regressions"] == [P2P[0]]


def test_missing_tests_count_as_failures():
    result = score({F2P[0]: "passed"}, F2P, P2P)
    assert result["reward"] == 0.0
    assert result["regressions_failed"] == 2


def test_skips_do_not_count_as_passes():
    result = score(outcomes(**{F2P[0]: "skipped", F2P[1]: "xfailed"}), F2P, P2P)
    assert result["reward"] == 0.0
