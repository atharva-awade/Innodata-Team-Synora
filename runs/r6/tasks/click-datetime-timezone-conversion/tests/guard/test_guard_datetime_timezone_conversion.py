from __future__ import annotations


def test_guard_datetime_default_parsing():
    import datetime
    import click

    dt_type = click.DateTime()
    res = dt_type.convert("2023-01-01 12:00:00", None, None)
    assert isinstance(res, datetime.datetime)
    assert res.tzinfo is None
    assert res.year == 2023


def test_guard_datetime_custom_formats():
    import datetime
    import click

    dt_type = click.DateTime(formats=["%Y/%m/%d"])
    res = dt_type.convert("2023/01/01", None, None)
    assert res == datetime.datetime(2023, 1, 1)


def test_guard_datetime_to_info_dict():
    import click

    dt_type = click.DateTime()
    info = dt_type.to_info_dict()
    assert isinstance(info, dict)


def test_guard_datetime_option_cli(runner):
    import click

    @click.command()
    @click.option("--dt", type=click.DateTime())
    def cli(dt):
        click.echo(dt.strftime("%Y-%m-%d"))

    result = runner.invoke(cli, ["--dt", "2023-01-01"])
    assert not result.exception
    assert "2023-01-01" in result.output
