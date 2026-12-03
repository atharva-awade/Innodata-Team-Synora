import pytest
import click

def test_c1_command_init_stores_on_error():
    def handle_err(ctx, exc):
        pass
    cmd = click.Command("test", on_error=handle_err)
    assert cmd.on_error is handle_err

    cmd_none = click.Command("test", on_error=None)
    assert cmd_none.on_error is None

def test_c2_click_exception_callback(runner):
    events = []
    def handle_err(ctx, exc):
        events.append((ctx, exc))

    @click.command(on_error=handle_err)
    def cli():
        raise click.ClickException("test click exception")

    result = runner.invoke(cli, [])
    assert len(events) == 1
    ctx, exc = events[0]
    assert isinstance(exc, click.ClickException)
    assert str(exc) == "test click exception"
    assert ctx is not None
    assert "test click exception" in result.output

def test_c3_abort_exception_callback(runner):
    events = []
    def handle_err(ctx, exc):
        events.append((ctx, exc))

    @click.command(on_error=handle_err)
    def cli():
        raise click.Abort()

    result = runner.invoke(cli, [])
    assert len(events) == 1
    ctx, exc = events[0]
    assert isinstance(exc, click.Abort)
    assert ctx is not None
    assert "Aborted!" in result.output

def test_c4_keyboard_interrupt_callback(runner):
    events = []
    def handle_err(ctx, exc):
        events.append((ctx, exc))

    @click.command(on_error=handle_err)
    def cli():
        raise KeyboardInterrupt()

    result = runner.invoke(cli, [])
    assert len(events) == 1
    ctx, exc = events[0]
    assert isinstance(exc, KeyboardInterrupt)

def test_c4_eof_error_callback(runner):
    events = []
    def handle_err(ctx, exc):
        events.append((ctx, exc))

    @click.command(on_error=handle_err)
    def cli():
        raise EOFError()

    result = runner.invoke(cli, [])
    assert len(events) == 1
    ctx, exc = events[0]
    assert isinstance(exc, EOFError)

def test_c5_no_on_error_standard_handling(runner):
    @click.command()
    def cli():
        raise click.ClickException("standard msg")

    result = runner.invoke(cli, [])
    assert result.exit_code != 0
    assert "standard msg" in result.output

    @click.command(on_error=None)
    def cli_none():
        raise click.ClickException("none msg")

    result_none = runner.invoke(cli_none, [])
    assert result_none.exit_code != 0
    assert "none msg" in result_none.output

def test_c6_standalone_mode_false_no_callback(runner):
    events = []
    def handle_err(ctx, exc):
        events.append(exc)

    @click.command(on_error=handle_err)
    def cli():
        raise click.ClickException("non-standalone")

    with pytest.raises(click.ClickException):
        cli.main(args=[], standalone_mode=False)

    assert len(events) == 0
