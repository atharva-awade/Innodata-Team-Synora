def test_guard_cli_runner_default_output(runner):
    import click
    @click.command()
    def cli():
        click.echo("hello")
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "hello" in result.output
    assert "hello" in result.stdout
    assert not result.stderr

def test_guard_cli_runner_catch_exceptions(runner):
    import click
    @click.command()
    def cli():
        raise RuntimeError("boom")
    result = runner.invoke(cli, catch_exceptions=True)
    assert result.exit_code == 1
    assert isinstance(result.exception, RuntimeError)

def test_guard_cli_runner_env(runner):
    import os
    import click
    @click.command()
    def cli():
        click.echo(os.environ.get("TEST_VAR", ""))
    result = runner.invoke(cli, env={"TEST_VAR": "works"})
    assert result.exit_code == 0
    assert "works" in result.output
