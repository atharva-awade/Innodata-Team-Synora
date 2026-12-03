import click
import pytest

def test_c1_assert_exit_code_mismatch(runner):
    @click.command()
    def cli():
        raise click.Abort()

    result = runner.invoke(cli)
    with pytest.raises(AssertionError) as exc_info:
        result.assert_exit_code(0)
    msg = str(exc_info.value)
    assert "0" in msg
    assert str(result.exit_code) in msg

def test_c2_assert_exit_code_success_and_chaining(runner):
    @click.command()
    def cli():
        click.echo("ok")

    result = runner.invoke(cli)
    ret = result.assert_exit_code(0)
    assert ret is result
    chained = result.assert_exit_code(0).assert_output("ok").assert_success()
    assert chained is result

def test_c3_assert_output_missing(runner):
    @click.command()
    def cli():
        click.echo("hello")

    result = runner.invoke(cli)
    with pytest.raises(AssertionError) as exc_info:
        result.assert_output("missing_text")
    msg = str(exc_info.value)
    assert result.output in msg

def test_c4_assert_success_nonzero(runner):
    @click.command()
    def cli():
        ctx = click.get_current_context()
        ctx.exit(1)

    result = runner.invoke(cli)
    with pytest.raises(AssertionError):
        result.assert_success()

def test_c5_assert_exception_details(runner):
    @click.command()
    def cli():
        raise ValueError("unique_exception_message_xyz")

    result = runner.invoke(cli, catch_exceptions=True)
    with pytest.raises(AssertionError) as exc_info:
        result.assert_success()
    assert "unique_exception_message_xyz" in str(exc_info.value)

def test_c6_assert_no_mutation(runner):
    @click.command()
    def cli():
        click.echo("test output")

    result = runner.invoke(cli)
    exit_code = result.exit_code
    output = result.output
    exception = result.exception
    
    result.assert_exit_code(0)
    result.assert_output("test output")
    result.assert_success()

    assert result.exit_code == exit_code
    assert result.output == output
    assert result.exception == exception
