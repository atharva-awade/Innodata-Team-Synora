# Custom help section hook for commands

I am currently trying to document environment variables and plugin-specific configurations within my command help output. Right now, there is no clean way to inject these sections, forcing me to either clutter the description or awkwardly append everything to the epilog. It would be incredibly helpful to have a `format_extra_sections` hook that allows me to insert custom content between the options and the epilog.

## What to build

Add Command.format_extra_sections hook to allow subclasses and mixins to inject custom help sections between options/arguments and epilog.

## Interface

- `def format_extra_sections(self, ctx: Context, formatter: HelpFormatter) -> None:`

## Requirements

1. Command must define a public format_extra_sections(self, ctx: Context, formatter: HelpFormatter) -> None method that acts as a no-op by default.
2. Command.format_help must call self.format_extra_sections(ctx, formatter) exactly once after formatting options and arguments and before formatting the epilog.
3. When a subclass overrides format_extra_sections to write content via the formatter, Command.get_help() must render that content strictly positioned between the options section and the epilog.

## Examples

Injecting a custom environment variables section in command help

```python
import click

class CustomCommand(click.Command):
    def format_extra_sections(self, ctx, formatter):
        with formatter.section("Environment Variables"):
            formatter.write_dl([("MY_VAR", "Controls custom behavior.")])

@click.command(cls=CustomCommand)
@click.option("--foo")
def cli(foo):
    """A command with custom help sections."""
    pass

if __name__ == "__main__":
    cli()
```

## Out of scope

- Unchanged: Standard help sections (usage, description, arguments, options, epilog) keep their existing rendering order and formatting when format_extra_sections is a no-op.
- Unchanged: `to_info_dict()` output schema and keys remain unmodified.
- Out of scope: Automatic discovery and rendering of environment variables or plugin documentation without explicit custom subclassing or hook implementation.
- Unchanged: Command.to_info_dict() must not add, remove, or modify any keys when format_extra_sections is present or overridden.
- Unchanged: When format_extra_sections performs no write operations, Command.get_help() output must remain byte-for-byte identical to existing output.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
