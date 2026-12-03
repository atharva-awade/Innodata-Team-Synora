import click

def test_guard_basic_option(runner):
    @click.command()
    @click.option("--name", default="World")
    def cli(name):
        click.echo(f"Hello {name}")

    result = runner.invoke(cli, ["--name", "Click"])
    assert not result.exception
    assert "Hello Click" in result.output

def test_guard_multiple_option(runner):
    @click.command()
    @click.option("--item", multiple=True)
    def cli(item):
        for i in item:
            click.echo(i)

    result = runner.invoke(cli, ["--item", "a", "--item", "b"])
    assert not result.exception
    assert result.output.splitlines() == ["a", "b"]

def test_guard_option_help(runner):
    @click.command()
    @click.option("--count", default=1, help="Number of greetings")
    def cli(count):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Number of greetings" in result.output
