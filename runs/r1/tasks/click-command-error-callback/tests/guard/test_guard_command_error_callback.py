import pytest
import click

def test_guard_click_exception_standalone(runner):
    @click.command()
    def cli():
        raise click.ClickException("normal error message")

    result = runner.invoke(cli, [])
    assert result.exit_code != 0
    assert "normal error message" in result.output

def test_guard_abort_exception_standalone(runner):
    @click.command()
    def cli():
        raise click.Abort()

    result = runner.invoke(cli, [])
    assert result.exit_code != 0
    assert "Aborted!" in result.output

def test_guard_non_standalone_propagates():
    @click.command()
    def cli():
        raise click.ClickException("propagate this")

    with pytest.raises(click.ClickException, match="propagate this"):
        cli.main(args=[], standalone_mode=False)

def test_guard_successful_command(runner):
    @click.command()
    def cli():
        click.echo("success")

    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "success" in result.output
