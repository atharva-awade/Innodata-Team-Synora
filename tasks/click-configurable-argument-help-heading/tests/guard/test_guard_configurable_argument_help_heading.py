import click


def test_guard_argument_help_default(runner):
    @click.command()
    @click.argument("name", help="The name to print")
    def cli(name):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Positional arguments:" in result.output
    assert "The name to print" in result.output


def test_guard_argument_help_options_only(runner):
    @click.command()
    @click.option("--count", default=1, help="number of greetings")
    def cli(count):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Positional arguments:" not in result.output
    assert "Options:" in result.output


def test_guard_to_info_dict():
    cmd = click.Command("test")
    info = cmd.to_info_dict(click.Context(cmd))
    assert isinstance(info, dict)
    assert info["name"] == "test"
    assert "argument_help_heading" not in info


def test_guard_argument_help_undocumented_omitted(runner):
    @click.command()
    @click.argument("src")
    @click.argument("dst")
    def cli(src, dst):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Positional arguments:" not in result.output
