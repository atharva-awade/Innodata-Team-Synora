import click
from click.shell_completion import ShellComplete, BashComplete

def test_guard_shell_complete_basic():
    @click.group()
    def cli():
        pass
    @cli.command()
    def hello():
        pass
    completer = ShellComplete(cli, {}, "prog", "_PROG")
    assert completer.prog_name == "prog"
    items = completer.get_completions(["he"], "he")
    assert any(item.value == "hello" for item in items)

def test_guard_bash_complete_init():
    @click.command()
    def cli():
        pass
    completer = BashComplete(cli, {}, "prog", "_PROG")
    assert completer.complete_var == "_PROG"

