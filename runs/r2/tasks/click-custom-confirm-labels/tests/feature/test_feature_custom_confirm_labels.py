import click
import pytest


def test_c1_confirm_none_labels_accepts_standard(runner):
    @click.command()
    def cli():
        res = click.confirm("Continue?", yes_text=None, no_text=None)
        click.echo(f"RESULT: {res}")

    result = runner.invoke(cli, input="yes\n")
    assert "RESULT: True" in result.output

    for bad_input in ["1\n", "true\n", "0\n", "false\n"]:
        res_bad = runner.invoke(cli, input=bad_input)
        assert "RESULT" not in res_bad.output or "Error" in res_bad.output or "invalid" in res_bad.output.lower()


def test_c2_confirm_custom_labels_case_insensitive(runner):
    @click.command()
    def cli():
        res = click.confirm("Continuar?", yes_text="si", no_text="no")
        click.echo(f"RESULT: {res}")

    result_upper = runner.invoke(cli, input="SI\n")
    assert "RESULT: True" in result_upper.output

    result_lower = runner.invoke(cli, input="si\n")
    assert "RESULT: True" in result_lower.output

    result_no = runner.invoke(cli, input="NO\n")
    assert "RESULT: False" in result_no.output

    @click.command()
    def cli_default():
        res = click.confirm("Continuar?", default=True, yes_text="s", no_text="n")
        click.echo(f"RESULT: {res}")

    result_default = runner.invoke(cli_default, input="\n")
    assert "RESULT: True" in result_default.output

    @click.command()
    def cli_no_default():
        res = click.confirm("Continuar?", default=None, yes_text="s", no_text="n")
        click.echo(f"RESULT: {res}")

    result_nodef = runner.invoke(cli_no_default, input="\n")
    assert "Error" in result_nodef.output or "invalid" in result_nodef.output.lower()

    @click.command()
    def cli_invalid():
        res = click.confirm("Continuar?", yes_text="s", no_text="n")
        click.echo(f"RESULT: {res}")

    result_inv = runner.invoke(cli_invalid, input="foo\n")
    assert "Error" in result_inv.output or "invalid" in result_inv.output.lower()


def test_c3_confirm_show_default_custom_labels(runner):
    @click.command()
    def cli():
        click.confirm("Continuar?", default=True, show_default=True, yes_text="s", no_text="n")

    result = runner.invoke(cli, input="s\n")
    assert "s" in result.output and "n" in result.output


def test_c4_confirm_default_none_custom_labels(runner):
    @click.command()
    def cli():
        click.confirm("Continuar?", default=None, yes_text="s", no_text="n")

    result = runner.invoke(cli, input="s\n")
    assert "[s/n]" in result.output or "s/n" in result.output


def test_c5_confirm_default_true_capitalizes_affirmative(runner):
    @click.command()
    def cli():
        click.confirm("Continuar?", default=True, yes_text="s", no_text="n")

    result = runner.invoke(cli, input="s\n")
    assert "[S/n]" in result.output or "S" in result.output


def test_c6_confirm_default_false_capitalizes_negative(runner):
    @click.command()
    def cli():
        click.confirm("Continuar?", default=False, yes_text="s", no_text="n")

    result = runner.invoke(cli, input="n\n")
    assert "[s/N]" in result.output or "N" in result.output
