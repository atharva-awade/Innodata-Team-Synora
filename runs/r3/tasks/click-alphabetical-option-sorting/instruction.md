# Configurable alphabetical option sorting in command help

I am currently building a CLI application with a large number of flags, and it has become difficult for users to locate specific options because they are strictly tied to their declaration order. It would be much more intuitive if the help output could be organized alphabetically. Please add a `sort_options` parameter to the `Command` constructor so that I can opt into an automatically sorted display for my users.

## What to build

Add a sort_options parameter to Command to optionally sort options alphabetically in help output.

## Interface

- `click.core.Command.__init__(self, name: str | None = None, context_settings: cabc.MutableMapping[str, t.Any] | None = None, callback: t.Callable[..., t.Any] | None = None, params: list[Parameter] | None = None, help: str | None = None, epilog: str | None = None, short_help: str | None = None, options_metavar: str | None = "[OPTIONS]", add_help_option: bool = True, no_args_is_help: bool = False, hidden: bool = False, deprecated: bool | str = False, sort_options: bool = False) -> None`
- `click.core.Command.format_options(self, ctx: Context, formatter: HelpFormatter) -> None`

## Requirements

1. Command must accept a sort_options boolean parameter in its constructor, defaulting to False.
2. When sort_options is True, Command.format_options must sort the collected option records alphabetically by their primary help spec or name.
3. When sort_options is False, Command.format_options must render option records in their original declaration order.
4. The automatically added help option must be included in the alphabetical sorting when sort_options is True.
5. Command.to_info_dict must not add or change any keys or values related to sort_options.

## Examples

Sorting options alphabetically

```python
import click

@click.command(sort_options=True)
@click.option('--zebra')
@click.option('--apple')
def cli(zebra, apple):
    pass

with click.Context(cli) as ctx:
    print(cli.get_help(ctx))
```

## Out of scope

- Unchanged: Argument ordering in positional arguments section remains governed by declaration order.
- Automatic option sorting across subcommand listings or groups is out of scope.
- Custom sorting order functions or comparator callbacks are not supported.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
