# Configurable positional arguments help section heading

I am currently working on localizing my CLI tool, but I have run into an issue where the "Positional Arguments" section heading in the help output is hardcoded and cannot be modified. This makes it impossible to translate the header or adjust the terminology to better fit my application's specific domain. I would like to request a new parameter, `argument_help_heading`, in the `Command` constructor to allow for full customization of this section title.

## What to build

Add argument_help_heading parameter to Command.__init__ to customize the positional arguments section heading in command help.

## Interface

- `click.core.Command.__init__(self, name: str | None, context_settings: cabc.MutableMapping[str, t.Any] | None = None, callback: t.Callable[..., t.Any] | None = None, params: list[Parameter] | None = None, help: str | None = None, epilog: str | None = None, short_help: str | None = None, options_metavar: str | None = "[OPTIONS]", add_help_option: bool = True, no_args_is_help: bool = False, hidden: bool = False, deprecated: bool | str = False, argument_help_heading: str = "Positional arguments") -> None`
- `click.core.Command.format_arguments(self, ctx: Context, formatter: HelpFormatter) -> None`

## Requirements

1. Command.__init__ must accept an argument_help_heading parameter defaulting to "Positional arguments" and store it as an instance attribute.
2. When Command.format_arguments formats help for arguments, it must use the command's argument_help_heading value as the section heading instead of the hardcoded default.
3. If no arguments have help or if no arguments are present, Command.format_arguments must omit the positional arguments section regardless of the argument_help_heading setting.
4. When Command is instantiated without specifying argument_help_heading, its help output must use "Positional arguments" as the heading for documented positional arguments, preserving exact backward compatibility.
5. Command.to_info_dict must not include argument_help_heading in its returned dictionary to ensure no change to existing to_info_dict() output keys.

## Examples

Configuring a custom argument help heading

```python
import click
@click.command(argument_help_heading="Input Files")
@click.argument("filename", help="Path to file.")
def cli(filename): pass
```

## Out of scope

- Unchanged: Default heading remains 'Positional arguments' when no custom heading is provided.
- Unchanged: to_info_dict() output structure and keys are strictly preserved.
- Out of scope: Global configuration or environment variables for argument help headings.
- Out of scope: Customizing option section headings.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
