def test_c1_argument_help_heading_init_and_attribute():
    import click
    cmd = click.Command("test", argument_help_heading="Custom Heading")
    assert cmd.argument_help_heading == "Custom Heading"

    cmd_default = click.Command("test")
    assert cmd_default.argument_help_heading == "Positional arguments"


def test_c2_format_arguments_uses_custom_heading(runner):
    import click
    @click.command(argument_help_heading="Input Arguments")
    @click.argument("filename", help="File to process")
    def cli(filename):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Input Arguments:" in result.output
    assert "Positional arguments:" not in result.output


def test_c3_format_arguments_omits_section_when_no_help(runner):
    import click
    @click.command(argument_help_heading="Custom Heading")
    @click.argument("filename")
    def cli(filename):
        pass

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Custom Heading:" not in result.output
    assert "Positional arguments:" not in result.output


def test_c4_default_argument_help_heading_attribute():
    import click
    cmd = click.Command("cli")
    assert cmd.argument_help_heading == "Positional arguments"


def test_c5_to_info_dict_excludes_argument_help_heading():
    import click
    cmd = click.Command("test", argument_help_heading="Custom")
    info = cmd.to_info_dict(click.Context(cmd))
    assert "argument_help_heading" not in info
