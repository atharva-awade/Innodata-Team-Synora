import click
import pytest


def test_guard_command_help_default_order(runner):
    @click.command()
    @click.option("--zebra")
    @click.option("--apple")
    def cli(zebra, apple):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "--zebra" in result.output
    assert "--apple" in result.output


def test_guard_command_to_info_dict():
    @click.command()
    def cli():
        pass

    info = cli.to_info_dict(click.Context(cli))
    assert info["name"] == "cli"


def test_guard_command_basic_invocation(runner):
    @click.command()
    @click.option("--name", default="World")
    def cli(name):
        click.echo(f"Hello {name}!")

    result = runner.invoke(cli, ["--name", "Click"])
    assert result.exit_code == 0
    assert "Hello Click!" in result.output
