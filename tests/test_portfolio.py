from synora.cartography import Cartography, Symbol
from synora.forge import CandidateResult
from synora.models import Clause, Contract, TaskBundle
from synora.portfolio import distance, fingerprint, select, touched_symbols


def _symbol(name, start, end, tests):
    return Symbol(
        qualname=name,
        kind="class",
        module="click.types",
        file="src/click/types.py",
        start=start,
        end=end,
        public=True,
        sample_tests=tests,
    )


CARTO = Cartography(
    target="click",
    commit="x",
    modules=["click.types"],
    exports=[],
    symbols=[
        _symbol("click.types.IntRange", 10, 40, ["t.int_a", "t.int_b"]),
        _symbol("click.types.IntRange.convert", 20, 30, ["t.int_a"]),
        _symbol("click.types.Choice", 50, 90, ["t.choice"]),
        _symbol("click.types.Path", 100, 160, ["t.path_a", "t.path_b"]),
    ],
    seams=[],
    covered_tests=0,
)


def _patch(start: int) -> str:
    return (
        "--- a/src/click/types.py\n+++ b/src/click/types.py\n"
        f"@@ -{start},2 +{start},3 @@\n x\n+y\n x\n"
    )


def _result(slug, axis, start, words, mutation=1.0, rounds=1):
    contract = Contract(
        slug=slug,
        title=slug,
        axis=axis,
        summary="s",
        clauses=[Clause(id="C1", text=words)],
    )
    bundle = TaskBundle(
        contract=contract,
        instruction="i",
        patch=_patch(start),
        feature_tests=[],
        metrics={
            "mutation_score": mutation,
            "patch_coverage": 1.0,
            "decoys": 2,
            "decoys_caught_by_own_clause": 2,
            "repair_rounds": rounds,
        },
    )
    return CandidateResult(axis=axis, slug=slug, title=slug, status="accepted", bundle=bundle)


def test_touched_symbols_keeps_the_innermost_overlapping_names():
    assert touched_symbols(_patch(22), CARTO) == ["click.types.IntRange.convert"]
    assert touched_symbols(_patch(120), CARTO) == ["click.types.Path"]


def test_distance_grows_with_different_axis_code_and_words():
    a = fingerprint(_result("task-a", "value-conversion", 22, "clamp integer range"), CARTO)
    b = fingerprint(_result("task-b", "value-conversion", 24, "clamp integer bounds"), CARTO)
    c = fingerprint(_result("task-c", "help-output", 120, "show path hints in help"), CARTO)
    assert distance(a, b) < distance(a, c)
    assert distance(a, a) == 0.0


def test_select_prefers_quality_first_then_spread():
    results = [
        _result("int-a", "value-conversion", 22, "clamp integer range", mutation=1.0),
        _result("int-b", "value-conversion", 24, "clamp integer bounds", mutation=0.95),
        _result("path", "help-output", 120, "show path hints", mutation=0.8),
        _result("choice", "parsing-rules", 60, "case folding choices", mutation=0.7, rounds=3),
    ]
    portfolio = select(results, CARTO, count=3)
    assert portfolio.chosen[0] == "int-a"
    assert "int-b" not in portfolio.chosen
    assert set(portfolio.chosen) == {"int-a", "path", "choice"}
    assert portfolio.min_distance > 0.5
    assert portfolio.order[1]["nearest"] == "int-a"


def test_flagged_tasks_are_placed_only_after_every_clean_one():
    results = [
        _result("task-a", "x-axis", 20, "alpha beta", mutation=1.0),
        _result("task-b", "y-axis", 55, "gamma delta", mutation=0.9),
        _result("task-c", "z-axis", 110, "epsilon zeta", mutation=0.8),
    ]
    flags = {"task-a": ["premise_true"]}
    portfolio = select(results, CARTO, count=2, flags=flags)
    assert "task-a" not in portfolio.chosen
    assert portfolio.flagged == flags
    assert select(results, CARTO, count=3, flags=flags).chosen[-1] == "task-a"


def test_tasks_below_the_strictest_bar_fill_in_after_those_that_meet_it():
    results = [
        _result("task-a", "x-axis", 20, "alpha beta", mutation=1.0),
        _result("task-b", "y-axis", 55, "gamma delta", mutation=0.9),
        _result("task-c", "z-axis", 110, "epsilon zeta", mutation=0.8),
    ]
    below = {"task-a": ["the reference patch adds only 4 lines of library code"], "task-c": []}
    portfolio = select(results, CARTO, count=2, below_bar=below)
    assert portfolio.chosen == ["task-b", "task-c"]
    assert portfolio.below_bar == {"task-a": below["task-a"]}
    assert select(results, CARTO, count=3, below_bar=below).chosen[-1] == "task-a"
    flagged = select(results, CARTO, count=3, flags={"task-b": ["design_sound"]}, below_bar=below)
    assert flagged.chosen == ["task-c", "task-a", "task-b"]
