import pytest
import click

def test_c1_envvar_resolver_invocation(runner):
    called = []
    def resolver(ctx, param):
        called.append((ctx, param))
        return "TEST_ENV"

    @click.command()
    @click.option("--val", envvar_resolver=resolver)
    def cli(val):
        pass

    runner.invoke(cli, [], env={"TEST_ENV": "foo"})
    assert len(called) == 1
    assert isinstance(called[0][0], click.Context)
    assert isinstance(called[0][1], click.Parameter)

def test_c2_envvar_resolver_string_resolution(runner, monkeypatch):
    monkeypatch.setenv("CUSTOM_ENV_VAR", "bar")
    param = click.Option(["--val"], envvar_resolver=lambda ctx, param: "CUSTOM_ENV_VAR")
    ctx = click.Context(click.Command("cli"))
    assert param.resolve_envvar_value(ctx) == "bar"

def test_c3_envvar_resolver_sequence_resolution(runner, monkeypatch):
    monkeypatch.setenv("SECOND_VAR", "val2")
    monkeypatch.setenv("FIRST_VAR", "")
    param = click.Option(["--val"], envvar_resolver=lambda ctx, param: ["FIRST_VAR", "SECOND_VAR", "THIRD_VAR"])
    ctx = click.Context(click.Command("cli"))
    assert param.resolve_envvar_value(ctx) == "val2"

def test_c4_envvar_resolver_fallback(runner, monkeypatch):
    monkeypatch.setenv("STATIC_VAR", "static_val")
    param_none = click.Option(["--val"], envvar="STATIC_VAR", envvar_resolver=lambda ctx, param: None)
    param_empty = click.Option(["--val"], envvar="STATIC_VAR", envvar_resolver=lambda ctx, param: [])
    ctx = click.Context(click.Command("cli"), auto_envvar_prefix="APP")
    assert param_none.resolve_envvar_value(ctx) == "static_val"
    assert param_empty.resolve_envvar_value(ctx) == "static_val"

def test_c5_envvar_resolver_absent_or_none(runner, monkeypatch):
    monkeypatch.setenv("STATIC_VAR", "std_val")
    param_absent = click.Option(["--val"], envvar="STATIC_VAR")
    param_none = click.Option(["--val"], envvar="STATIC_VAR", envvar_resolver=None)
    ctx = click.Context(click.Command("cli"))
    assert param_absent.resolve_envvar_value(ctx) == "std_val"
    assert param_none.resolve_envvar_value(ctx) == "std_val"
