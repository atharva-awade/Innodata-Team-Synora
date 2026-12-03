from __future__ import annotations
import pytest
import click

def test_c1_constructors_accept_step():
    rng_int = click.IntRange(0, 10, step=2)
    assert rng_int.step == 2
    rng_float = click.FloatRange(0.0, 1.0, step=0.25)
    assert rng_float.step == 0.25

def test_c2_step_alignment_validation():
    rng_min = click.IntRange(min=2, max=10, step=3)
    assert rng_min(2) == 2
    assert rng_min(5) == 5
    assert rng_min(8) == 8
    
    rng_zero = click.IntRange(min=None, max=10, step=3)
    assert rng_zero(0) == 0
    assert rng_zero(3) == 3
    assert rng_zero(-3) == -3

    rng_f_min = click.FloatRange(min=1.0, max=5.0, step=1.5)
    assert rng_f_min(1.0) == 1.0
    assert rng_f_min(2.5) == 2.5

    rng_f_zero = click.FloatRange(min=None, max=5.0, step=1.5)
    assert rng_f_zero(0.0) == 0.0
    assert rng_f_zero(1.5) == 1.5
    assert rng_f_zero(-1.5) == -1.5

def test_c3_step_violation_raises_bad_parameter():
    rng = click.IntRange(min=0, max=10, step=2)
    with pytest.raises(click.BadParameter):
        rng(3)

def test_c4_clamp_with_step_fails():
    rng = click.IntRange(min=0, max=10, step=3, clamp=True)
    with pytest.raises(click.BadParameter):
        rng(4)

def test_c5_float_range_precision_tolerances():
    rng = click.FloatRange(min=0.0, max=1.0, step=0.1)
    val = 0.1 + 0.1 + 0.1
    assert rng(val) == val
