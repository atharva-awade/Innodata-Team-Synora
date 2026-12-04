import pytest
import click

def test_guard_standard_envvar(runner, monkeypatch):
    monkeypatch.setenv("MY_VAR", "my_value")
    @click.command()
    @click.option("--my-var", envvar="MY_VAR")
    def cli(my_var):
        click.echo(my_var)

    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "my_value" in result.output


def test_guard_resolve_envvar_value_method():
    param = click.Option(["--foo"], envvar="FOO")
    assert hasattr(param, "resolve_envvar_value")
    assert callable(param.resolve_envvar_value)
