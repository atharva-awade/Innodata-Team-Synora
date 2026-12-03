import click
import pytest

def test_guard_runner_invoke_basic(runner):
    @click.command()
    def hello():
        click.echo("Hello World!")

    result = runner.invoke(hello)
    assert result.exit_code == 0
    assert "Hello World!" in result.output

def test_guard_runner_invoke_exit_code(runner):
    @click.command()
    def fail():
        raise click.ClickException("failed")

    result = runner.invoke(fail)
    assert result.exit_code != 0

def test_guard_result_attributes(runner):
    @click.command()
    def cli():
        click.echo("data")

    result = runner.invoke(cli)
    assert hasattr(result, "exit_code")
    assert hasattr(result, "output")
    assert hasattr(result, "exception")
