def test_guard_command_completion():
    from click.core import Command, Option
    from click.shell_completion import ShellComplete
    cli = Command("cli", params=[Option(["-t", "--test"])])
    comp = ShellComplete(cli, {}, cli.name, "_CLICK_COMPLETE")
    words = [c.value for c in comp.get_completions([], "-")]
    assert "-t" in words
    assert "--test" in words


def test_guard_group_completion():
    from click.core import Command, Group
    from click.shell_completion import ShellComplete
    cli = Group("cli", commands=[Command("x"), Command("y")])
    comp = ShellComplete(cli, {}, cli.name, "_CLICK_COMPLETE")
    words = [c.value for c in comp.get_completions([], "")]
    assert "x" in words
    assert "y" in words


def test_guard_option_custom_completion():
    def custom(ctx, param, incomplete):
        return [incomplete.upper()]
    from click.core import Command, Argument
    from click.shell_completion import ShellComplete
    cli = Command(
        "cli",
        params=[
            Argument(["x"]),
            Argument(["y"]),
            Argument(["z"], shell_complete=custom),
        ],
    )
    comp = ShellComplete(cli, {}, cli.name, "_CLICK_COMPLETE")
    words = [c.value for c in comp.get_completions(["a", "b"], "c")]
    assert "C" in words
