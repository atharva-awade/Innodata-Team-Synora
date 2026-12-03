# Add completion callback hook to Command for custom post-processing of completion items

I am currently trying to implement custom filtering and formatting for completion items across an entire command, but I find that I have to manually replicate this logic for every individual parameter. It would be much more efficient if I could define a single `completion_callback` on the `Command` object to handle post-processing for all generated items. Please add a parameter to the `Command` constructor that allows me to pass a callable for this purpose.

## What to build

Add a completion_callback parameter to Command.__init__ accepting a callable that post-processes completion items in shell_complete().

## Interface

- `Command.__init__(self, name: str | None, context_settings: cabc.MutableMapping[str, t.Any] | None = None, callback: t.Callable[..., t.Any] | None = None, params: list[Parameter] | None = None, help: str | None = None, epilog: str | None = None, short_help: str | None = None, options_metavar: str | None = "[OPTIONS]", add_help_option: bool = True, no_args_is_help: bool = False, hidden: bool = False, deprecated: bool | str = False, completion_callback: t.Callable[[Context, list[str], str, list[CompletionItem]], list[CompletionItem]] | None = None) -> None`
- `Command.shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]`

## Requirements

1. Command.__init__ must accept a completion_callback parameter defaulting to None and store it on the command instance.
2. When Command.shell_complete() is invoked, it must collect completion items from parameters and subcommands, and then invoke completion_callback with (ctx, ctx.args, incomplete, items) if configured.
3. Command.shell_complete() must return the list of CompletionItem objects returned by completion_callback.
4. When completion_callback is None, Command.shell_complete() must return the collected completion items unmodified.
5. Command.shell_complete() must not invoke completion_callback if completion_callback is None.

## Examples

Using completion_callback to filter completions

```python
@click.command(completion_callback=lambda ctx, args, incomplete, items: [item for item in items if not item.value.startswith("hidden")])
def cli(): pass
```

## Out of scope

- Unchanged: Parameter-specific shell completion functions keep working as before.
- Unchanged: Existing command completion behavior without callback remains byte for byte identical.
- No modification to to_info_dict() output keys.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
