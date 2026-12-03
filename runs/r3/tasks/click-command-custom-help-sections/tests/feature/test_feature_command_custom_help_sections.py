import click
import pytest

def test_c1_format_extra_sections_noop():
    cmd = click.Command("test")
    ctx = click.Context(cmd)
    formatter = click.HelpFormatter()
    assert hasattr(cmd, "format_extra_sections")
    assert cmd.format_extra_sections(ctx, formatter) is None

def test_c2_format_help_calls_format_extra_sections_once():
    class SpyCommand(click.Command):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.calls = 0
        def format_extra_sections(self, ctx, formatter):
            self.calls += 1
            super().format_extra_sections(ctx, formatter)

    cmd = SpyCommand("test", epilog="epilog")
    ctx = click.Context(cmd)
    formatter = click.HelpFormatter()
    cmd.format_help(ctx, formatter)
    assert cmd.calls == 1

def test_c3_format_extra_sections_positioning():
    class CustomCommand(click.Command):
        def format_extra_sections(self, ctx, formatter):
            with formatter.section("Custom Section"):
                formatter.write_text("Custom Content")

    cmd = CustomCommand("test", epilog="My Epilog")
    help_text = cmd.get_help(click.Context(cmd))
    assert "Custom Section" in help_text
    assert "Custom Content" in help_text
    assert help_text.index("Custom Section") < help_text.index("My Epilog")


