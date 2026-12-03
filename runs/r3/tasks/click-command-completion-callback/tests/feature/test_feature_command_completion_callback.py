def test_c1_completion_callback_init_default_and_storage():
    from click.core import Command
    
    def cb(ctx, args, incomplete, items):
        return items
        
    cmd_none = Command("test")
    assert cmd_none.completion_callback is None
    
    cmd_custom = Command("test", completion_callback=cb)
    assert cmd_custom.completion_callback is cb


def test_c2_completion_callback_invoked_args(runner):
    from click.core import Command, Context, Option
    
    invoked = []
    def cb(ctx, args, incomplete, items):
        invoked.append((ctx, args, incomplete, items))
        return items
        
    cmd = Command("test", params=[Option(["--help"])], completion_callback=cb)
    ctx = Context(cmd, info_name="test")
    cmd.shell_complete(ctx, "--h")
    assert len(invoked) == 1
    assert invoked[0][2] == "--h"


def test_c3_completion_callback_returns_custom_items():
    from click.core import Command, Context, Option
    from click.shell_completion import CompletionItem
    
    def cb(ctx, args, incomplete, items):
        return [CompletionItem("custom")]
        
    cmd = Command("test", params=[Option(["--help"])], completion_callback=cb)
    ctx = Context(cmd, info_name="test")
    result = cmd.shell_complete(ctx, "")
    assert len(result) == 1
    assert result[0].value == "custom"


def test_c4_completion_callback_none_returns_unmodified():
    from click.core import Command, Context, Option
    
    cmd = Command("test", params=[Option(["--help"])], completion_callback=None)
    ctx = Context(cmd, info_name="test")
    result = cmd.shell_complete(ctx, "--h")
    assert any(item.value == "--help" for item in result)


def test_c5_completion_callback_none_not_invoked():
    from click.core import Command, Context, Option
    
    cmd = Command("test", params=[Option(["--help"])], completion_callback=None)
    ctx = Context(cmd, info_name="test")
    result = cmd.shell_complete(ctx, "--h")
    assert isinstance(result, list)
