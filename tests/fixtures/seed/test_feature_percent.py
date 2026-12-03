import pytest

import click


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("45%", 0.45), ("45", 0.45), ("0%", 0.0), ("100", 1.0), (" 12.5 % ", 0.125)],
)
def test_percent_converts_to_fraction(runner, raw, expected):
    @click.command()
    @click.option("--share", type=click.Percent())
    def cli(share):
        click.echo(repr(share))

    result = runner.invoke(cli, ["--share", raw])
    assert result.exit_code == 0, result.output
    assert float(result.output) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["150", "-1%", "lots", ""])
def test_percent_rejects_invalid_values(runner, raw):
    @click.command()
    @click.option("--share", type=click.Percent())
    def cli(share):
        click.echo(repr(share))

    result = runner.invoke(cli, ["--share", raw])
    assert result.exit_code == 2
    assert "Invalid value for '--share'" in result.output
