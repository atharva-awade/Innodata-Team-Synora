from __future__ import annotations
import pytest
import click

def test_guard_int_range_basic():
    rng = click.IntRange(0, 10)
    assert rng(5) == 5
    with pytest.raises(click.BadParameter):
        rng(15)

def test_guard_float_range_basic():
    rng = click.FloatRange(0.0, 1.0)
    assert rng(0.5) == 0.5
    with pytest.raises(click.BadParameter):
        rng(1.5)

def test_guard_int_range_clamp():
    rng = click.IntRange(0, 10, clamp=True)
    assert rng(15) == 10
    assert rng(-5) == 0

def test_guard_to_info_dict():
    rng = click.IntRange(0, 10)
    info = rng.to_info_dict()
    assert info["min"] == 0
    assert info["max"] == 10
