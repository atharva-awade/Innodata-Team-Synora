import click


def test_guard_confirm_basic(runner):
    @click.command()
    def cli():
        if click.confirm("Continue?"):
            click.echo("OK")
        else:
            click.echo("Abort")

    result = runner.invoke(cli, input="y\n")
    assert "OK" in result.output

    result2 = runner.invoke(cli, input="n\n")
    assert "Abort" in result2.output


def test_guard_prompt_basic(runner):
    @click.command()
    def cli():
        val = click.prompt("Your name")
        click.echo(f"Hello {val}")

    result = runner.invoke(cli, input="Alice\n")
    assert "Hello Alice" in result.output


def test_guard_confirm_default(runner):
    @click.command()
    def cli():
        if click.confirm("Continue?", default=True):
            click.echo("Default Yes")
        else:
            click.echo("Default No")

    result = runner.invoke(cli, input="\n")
    assert "Default Yes" in result.output
