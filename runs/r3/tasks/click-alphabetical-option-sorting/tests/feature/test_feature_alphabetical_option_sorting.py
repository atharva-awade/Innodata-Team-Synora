import click
import pytest


def test_c1_sort_options_default_and_init():
    cmd = click.Command("test", sort_options=True)
    assert cmd.sort_options is True
    cmd_default = click.Command("test")
    assert cmd_default.sort_options is False


def test_c2_sort_options_true(runner):
    @click.command(sort_options=True)
    @click.option("--zebra")
    @click.option("--apple")
    def cli(zebra, apple):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert result.output.index("--apple") < result.output.index("--zebra")


def test_c3_sort_options_false_declaration_order(runner):
    @click.command(sort_options=False)
    @click.option("--zebra")
    @click.option("--apple")
    def cli(zebra, apple):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert result.output.index("--zebra") < result.output.index("--apple")


def test_c4_help_option_included_in_sorting(runner):
    @click.command(sort_options=True)
    @click.option("--zebra")
    @click.option("--apple")
    def cli(zebra, apple):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    idx_apple = result.output.index("--apple")
    idx_help = result.output.index("--help")
    idx_zebra = result.output.index("--zebra")
    assert idx_apple < idx_help < idx_zebra


def test_c5_to_info_dict():
    cmd = click.Command("test", sort_options=True)
    ctx = click.Context(cmd)
    info = cmd.to_info_dict(ctx)
    cmd_false = click.Command("test", sort_options=False)
    info_false = cmd_false.to_info_dict(click.Context(cmd_false))
    assert info == info_false
    assert "sort_options" not in info
