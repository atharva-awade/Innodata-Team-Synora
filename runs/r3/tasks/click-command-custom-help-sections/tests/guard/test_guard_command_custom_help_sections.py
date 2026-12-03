import click

def test_guard_command_get_help(runner):
    @click.command(help="A test command", epilog="An epilog")
    @click.option("--foo", help="Foo option")
    def cli(foo):
        pass
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "A test command" in result.output
    assert "--foo" in result.output
    assert "An epilog" in result.output

def test_guard_command_to_info_dict():
    @click.command()
    @click.option("--foo")
    def cli(foo):
        pass
    info = cli.to_info_dict(click.Context(cli))
    assert "params" in info
    assert "name" in info
    assert info["name"] == "cli"

def test_guard_command_format_help():
    cmd = click.Command("cli", help="help text")
    ctx = click.Context(cmd)
    formatter = click.HelpFormatter()
    cmd.format_help(ctx, formatter)
    output = formatter.getvalue()
    assert "help text" in output
