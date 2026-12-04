from synora.text import failure_block, normalize

LOG = """\
============================= FAILURES =============================
_________________________ test_c1_converts _________________________
tests/test_feature_demo.py:10: in test_c1_converts
    assert result.exit_code == 0
E   AssertionError: <Result object at 0x7f3a2b1c4d50>
_________________________ test_c2_rejects __________________________
tests/test_feature_demo.py:20: in test_c2_rejects
    assert False
=========================== short test summary info ===================
FAILED tests/test_feature_demo.py::test_c1_converts - AssertionError
2 failed, 10 passed in 1.42s
"""


def test_normalize_removes_unstable_fragments():
    text = "done in 3.21s at 0x7f3a2b1c4d50 under /tmp/pytest-of-root/pytest-7/x (0:00:12)"
    assert normalize(text) == "done in <time> at 0x<addr> under <tmp> (<time>)"


def test_failure_block_returns_only_the_named_section():
    block = failure_block(LOG, "tests/test_feature_demo.py::test_c1_converts")
    assert block.startswith("___") and "test_c1_converts" in block
    assert "test_c2_rejects" not in block
    assert "0x<addr>" in block


def test_failure_block_falls_back_to_matching_lines():
    assert failure_block("ERROR tests/x.py::test_gone - boom\n", "tests/x.py::test_gone") == (
        "ERROR tests/x.py::test_gone - boom"
    )


def test_tidy_python_examples_splits_semicolon_one_liners_only_when_needed():
    from synora.text import tidy_python_examples

    squeezed = (
        'Intro\n\n```python\nimport click; @click.command(); def cli(): pass; x = "a; b"\n```\n'
    )
    tidy = tidy_python_examples(squeezed)
    assert '```python\nimport click\n@click.command()\ndef cli(): pass\nx = "a; b"\n```' in tidy

    fine = "```python\nx = 1; y = 2\n```\n"
    assert tidy_python_examples(fine) == fine
    broken = "```python\ndef (:\n```\n"
    assert tidy_python_examples(broken) == broken


def test_normalize_hides_shortened_reprs():
    text = "E   assert [<click.shell...7fdc07e449c0>] == [<click.shell...7fdc07e47080>]"
    assert normalize(text) == "E   assert [<click.shell...<addr>>] == [<click.shell...<addr>>]"


def test_strip_controls_keeps_text_and_layout():
    from synora.text import strip_controls

    assert strip_controls("click.confirm('\x89\x90\x91Continuar?')\n\tok") == (
        "click.confirm('Continuar?')\n\tok"
    )
    assert strip_controls("\u2019 ¿qué? \x00\x1b") == "\u2019 ¿qué? "


def test_failure_block_stops_before_the_closing_count_line():
    log = (
        "_________ test_last _________\n"
        "    assert 1 == 2\n"
        "E   assert 1 == 2\n"
        "1 failed, 2445 passed, 24 skipped, 1 xfailed in 3.10s\n"
    )
    assert failure_block(log, "tests/x.py::test_last") == (
        "_________ test_last _________\n    assert 1 == 2\nE   assert 1 == 2"
    )
