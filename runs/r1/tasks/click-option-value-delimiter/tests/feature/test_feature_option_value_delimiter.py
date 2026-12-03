import click

def test_c1_delimiter_init(runner):
    opt1 = click.Option(["--tag"], delimiter=",")
    assert opt1.delimiter == ","
    opt2 = click.Option(["--tag"], delimiter=None)
    assert opt2.delimiter is None

def test_c2_delimiter_splits_string(runner):
    @click.command()
    @click.option("--tag", delimiter=",")
    def cli(tag):
        click.echo(repr(tag))

    result = runner.invoke(cli, ["--tag", "foo,bar,baz"])
    assert not result.exception
    assert result.output.strip() == "('foo', 'bar', 'baz')"

def test_c3_delimiter_multiple(runner):
    @click.command()
    @click.option("--tag", delimiter=",", multiple=True)
    def cli(tag):
        click.echo(repr(tag))

    result = runner.invoke(cli, ["--tag", "foo,bar", "--tag", "baz,qux"])
    assert not result.exception
    assert result.output.strip() == "('foo', 'bar', 'baz', 'qux')"

def test_c4_no_delimiter_no_splitting(runner):
    @click.command()
    @click.option("--tag", delimiter=None)
    def cli(tag):
        click.echo(repr(tag))

    result = runner.invoke(cli, ["--tag", "foo,bar,baz"])
    assert not result.exception
    assert result.output.strip() == "'foo,bar,baz'"

def test_c5_non_string_values_not_split(runner):
    @click.command()
    @click.option("--flag", is_flag=True, delimiter=",", flag_value=123)
    def cli(flag):
        click.echo(repr(flag))

    result = runner.invoke(cli, ["--flag"])
    assert not result.exception
    assert result.output.strip() == "123"
