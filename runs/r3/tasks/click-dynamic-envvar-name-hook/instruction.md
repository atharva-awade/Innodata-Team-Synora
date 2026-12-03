# Dynamic environment variable name resolution via parameter hook

I am currently working with a large codebase that requires complex, dynamic environment variable naming conventions that don't fit into the existing static prefix or explicit string patterns. It is currently awkward to manage these naming requirements because I have to manually override parameter resolution logic outside of the standard configuration flow. I would like to see an `envvar_resolver` hook added to parameters, which would allow me to define a custom function to determine the environment variable name at runtime.

## What to build

Add an envvar_resolver parameter hook to dynamically determine environment variable names during parameter value resolution.

## Interface

- `click.Parameter.__init__(param_decls: cabc.Sequence[str] | None = None, type: types.ParamType[t.Any] | t.Any | None = None, required: bool = False, default: t.Any | t.Callable[[], t.Any] | None = UNSET, callback: t.Callable[[Context, Parameter, t.Any], t.Any] | None = None, nargs: int | None = None, multiple: bool = False, metavar: str | None = None, expose_value: bool = True, is_eager: bool = False, envvar: str | cabc.Sequence[str] | None = None, shell_complete: t.Callable[[Context, Parameter, str], list[CompletionItem] | list[str]] | None = None, deprecated: bool | str = False, help: str | None = None, envvar_resolver: t.Callable[[Context, Parameter], str | cabc.Sequence[str] | None] | None = None)`
- `click.Option.__init__(param_decls: cabc.Sequence[str] | None = None, show_default: bool | str | None = None, prompt: bool | str = False, confirmation_prompt: bool | str = False, prompt_required: bool = True, hide_input: bool = False, is_flag: bool | None = None, flag_value: t.Any = UNSET, multiple: bool = False, count: bool = False, allow_from_autoenv: bool = True, type: types.ParamType[t.Any] | t.Any | None = None, help: str | None = None, hidden: bool = False, show_choices: bool = True, show_envvar: bool = False, deprecated: bool | str = False, envvar_resolver: t.Callable[[Context, Parameter], str | cabc.Sequence[str] | None] | None = None, **attrs: t.Any)`
- `click.Argument.__init__(param_decls: cabc.Sequence[str], required: bool | None = None, help: str | None = None, envvar_resolver: t.Callable[[Context, Parameter], str | cabc.Sequence[str] | None] | None = None, **attrs: t.Any)`
- `click.Parameter.resolve_envvar_value(ctx: Context) -> str | None`

## Requirements

1. When checking environment variables for a parameter configured with an envvar_resolver, Click must invoke the callable as envvar_resolver(ctx, self) passing the current Context and Parameter instances.
2. If envvar_resolver returns a non-empty string, Parameter.resolve_envvar_value must treat that string as the target environment variable name and return its value from os.environ if present and non-empty.
3. If envvar_resolver returns a sequence of strings, Parameter.resolve_envvar_value must check each environment variable name in the sequence in order and return the value of the first one found in os.environ that is non-empty.
4. If envvar_resolver returns None or an empty collection, Parameter.resolve_envvar_value must fall back to evaluating static envvar declarations and auto_envvar_prefix rules.
5. If envvar_resolver is not provided or set to None, Parameter.resolve_envvar_value must execute standard environment variable resolution without invoking any resolver.

## Examples

Using envvar_resolver to dynamically resolve environment variables

```python
import click
import os

@click.command()
@click.option('--port', envvar_resolver=lambda ctx, param: f'APP_{param.name.upper()}')
def cli(port):
    click.echo(f'port: {port}')

os.environ['APP_PORT'] = '8080'
cli(['--port'], standalone_mode=False)
```

## Out of scope

- Unchanged: to_info_dict() output structure and keys remain completely unchanged.
- Unchanged: Static envvar and auto_envvar_prefix behavior remain unchanged when envvar_resolver is not used or returns None.
- Out of scope: Modifying context-level environment variable resolution or global environment variable hooks.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
