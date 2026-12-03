import click


def test_guard_runner_invoke_basic(runner):
    @click.command()
    def cli():
        click.echo("guard ok")

    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "guard ok" in result.output


def test_guard_runner_invoke_exit_code(runner):
    @click.command()
    def cli():
        raise click.ClickException("error")

    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert result.exception is not None


def test_guard_runner_invoke_catch_exceptions_false(runner):
    @click.command()
    def cli():
        raise ValueError("fail")

    try:
        runner.invoke(cli, catch_exceptions=False)
        raised = False
    except ValueError:
        raised = True
    assert raised


def test_guard_runner_invoke_env(runner):
    import os

    @click.command()
    def cli():
        click.echo(os.environ.get("MY_VAR", ""))

    result = runner.invoke(cli, env={"MY_VAR": "hello_env"})
    assert result.exit_code == 0
    assert "hello_env" in result.output
