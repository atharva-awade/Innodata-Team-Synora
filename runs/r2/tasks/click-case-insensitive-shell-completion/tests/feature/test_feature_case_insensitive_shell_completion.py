import click
from click.shell_completion import ShellComplete, BashComplete, ZshComplete, FishComplete, PowerShellComplete

def test_c1_default_case_sensitivity():
    ctx = click.Context(click.Command("foo"))
    assert ctx.completion_case_sensitive is True
    completer = ShellComplete(click.Command("foo"), {}, "prog", "_PROG")
    assert completer.completion_case_sensitive is True

def test_c2_accepts_completion_case_sensitive():
    ctx = click.Context(click.Command("foo"), completion_case_sensitive=False)
    assert ctx.completion_case_sensitive is False
    completer = ShellComplete(click.Command("foo"), {}, "prog", "_PROG", completion_case_sensitive=False)
    assert completer.completion_case_sensitive is False

def test_c3_case_insensitive_get_completions():
    @click.group()
    def cli():
        pass
    @cli.command(name="FOO")
    def foo():
        pass
    completer = ShellComplete(cli, {}, "prog", "_PROG", completion_case_sensitive=False)
    items = completer.get_completions(["f"], "f")
    assert any(item.value == "FOO" for item in items)

def test_c4_case_sensitive_get_completions():
    @click.group()
    def cli():
        pass
    @cli.command(name="FOO")
    def foo():
        pass
    completer = ShellComplete(cli, {}, "prog", "_PROG", completion_case_sensitive=True)
    items = completer.get_completions(["f"], "f")
    assert not any(item.value == "FOO" for item in items)
    items_upper = completer.get_completions(["F"], "F")
    assert any(item.value == "FOO" for item in items_upper)

def test_c5_subclasses_accept_parameter():
    cli = click.Command("foo")
    for cls in [BashComplete, ZshComplete, FishComplete, PowerShellComplete]:
        completer = cls(cli, {}, "prog", "_PROG", completion_case_sensitive=False)
        assert completer.completion_case_sensitive is False
