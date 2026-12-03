import inspect
import time
import pytest
import click


def test_c1_timeout_parameter_signature_and_default(runner):
    sig = inspect.signature(runner.invoke)
    assert "timeout" in sig.parameters
    param = sig.parameters["timeout"]
    assert param.default is None

    @click.command()
    def cli():
        pass

    result_none = runner.invoke(cli, timeout=None)
    assert result_none.exit_code == 0
    result_int = runner.invoke(cli, timeout=1)
    assert result_int.exit_code == 0
    result_float = runner.invoke(cli, timeout=1.0)
    assert result_float.exit_code == 0


def test_c2_timeout_raises_timeout_error(runner):
    @click.command()
    def slow_cli():
        time.sleep(1.0)

    with pytest.raises(TimeoutError):
        runner.invoke(slow_cli, timeout=0.01, catch_exceptions=False)


def test_c3_timeout_catches_and_sets_result(runner):
    @click.command()
    def slow_cli():
        time.sleep(1.0)

    result = runner.invoke(slow_cli, timeout=0.01, catch_exceptions=True)
    assert isinstance(result.exception, TimeoutError)
    assert result.exit_code == 1


def test_c4_timeout_captures_output(runner):
    @click.command()
    def output_cli():
        click.echo("stdout message")
        click.echo("stderr message", err=True)
        time.sleep(1.0)

    result = runner.invoke(output_cli, timeout=0.05, catch_exceptions=True)
    assert "stdout message" in result.stdout
    assert "stderr message" in result.stderr
    assert "stdout message" in result.output
    assert "stderr message" in result.output


def test_c5_timeout_completes_within_timeout(runner):
    @click.command()
    def fast_cli():
        click.echo("fast")

    result = runner.invoke(fast_cli, timeout=5.0)
    assert result.exit_code == 0
    assert result.exception is None
    assert "fast" in result.output
    if hasattr(result, "timed_out"):
        assert not result.timed_out


def test_c6_timeout_none_no_time_limit(runner):
    @click.command()
    def long_cli():
        time.sleep(0.1)
        click.echo("done long")

    result = runner.invoke(long_cli, timeout=None)
    assert result.exit_code == 0
    assert result.exception is None
    assert "done long" in result.output
