from __future__ import annotations
import pytest

def test_guard_uuid_option_default(runner):
    import click
    @click.command()
    @click.option("--u", type=click.UUID, default="ba122011-349f-423b-873b-9d6a79c688ab")
    def cli(u):
        click.echo(f"U:[{u}]")

    result = runner.invoke(cli, [])
    assert not result.exception
    assert "ba122011-349f-423b-873b-9d6a79c688ab" in result.output

def test_guard_uuid_option_hyphenated(runner):
    import click
    @click.command()
    @click.option("--u", type=click.UUID)
    def cli(u):
        click.echo(f"U:[{u}]")

    result = runner.invoke(cli, ["--u=821592c1-c50e-4971-9cd6-e89dc6832f86"])
    assert not result.exception
    assert "821592c1-c50e-4971-9cd6-e89dc6832f86" in result.output

def test_guard_uuid_option_invalid(runner):
    import click
    @click.command()
    @click.option("--u", type=click.UUID)
    def cli(u):
        click.echo(f"U:[{u}]")

    result = runner.invoke(cli, ["--u=x"])
    assert result.exit_code != 0
    assert "is not a valid UUID" in result.output

