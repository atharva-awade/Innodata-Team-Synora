# Behavioural Contract for Command Error Callback

I am currently trying to implement centralized error logging and telemetry across my CLI tools, but I find it difficult to capture `ClickException` or `Abort` events without resorting to complex command subclassing. It would be much more convenient if I could simply pass an `on_error` callback to `Command.__init__`. This would allow me to intercept these failures directly within the command lifecycle and handle them consistently without modifying the underlying structure of my commands.

## What to build

Add an optional on_error callback parameter to Command.__init__ to intercept ClickException and Abort events in Command.main before exit.

## Interface

- `Command.__init__(self, name: str | None, context_settings: cabc.MutableMapping[str, t.Any] | None = None, callback: t.Callable[..., t.Any] | None = None, params: list[Parameter] | None = None, help: str | None = None, epilog: str | None = None, short_help: str | None = None, options_metavar: str | None = "[OPTIONS]", add_help_option: bool = True, no_args_is_help: bool = False, hidden: bool = False, deprecated: bool | str = False, on_error: t.Callable[[Context, BaseException], t.Any] | None = None) -> None`

## Requirements

1. Command.__init__ must accept an optional on_error callable parameter and store it on the command instance.
2. When Command.main catches a ClickException in standalone mode, it must invoke on_error(ctx, exception) with the active context and the caught exception instance prior to displaying the exception and exiting.
3. When Command.main catches an Abort exception in standalone mode, it must invoke on_error(ctx, exception) with the active context and the caught exception instance prior to reporting the abort and exiting.
4. When Command.main catches a KeyboardInterrupt or EOFError in standalone mode, it must invoke on_error(ctx, exception) with the active context and the caught exception instance prior to reporting the abort and exiting.
5. If on_error is not provided or is None, Command.main must execute standard error handling and exit behavior without invoking any error callback.
6. Command.main must not invoke on_error when standalone_mode is set to False.

## Examples

Attaching an error callback to a Command

```python
import click

def handle_error(ctx, exc):
    print(f"Error caught in command {ctx.info_name}: {exc}")

@click.command(on_error=handle_error)
def cli():
    raise click.ClickException("Something went wrong")

if __name__ == "__main__":
    cli()
```

Running the command with error callback

```console
$ python cli.py
Error caught in command cli: Something went wrong
Error: Something went wrong
```

## Out of scope

- Unchanged: Subclassing Command to handle exceptions remains supported.
- Unchanged: Non-standalone mode propagates exceptions directly without triggering on_error.
- Out of scope: Adding error callbacks to Context or individual Parameter parsing functions.
- Out of scope: Changing to_info_dict() output or schema.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
