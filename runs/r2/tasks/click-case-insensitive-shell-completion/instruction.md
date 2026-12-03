# Case-insensitive shell completion matching

I am currently building a CLI where my command and option names use mixed casing for readability. Right now, the shell completion feature only triggers on exact matches, which forces users to type everything in the correct case to see suggestions. I would like to add an option to enable case-insensitive matching so that users can find the correct commands regardless of how they capitalize their input.

## What to build

Add support for case-insensitive shell completion matching in Context and ShellComplete.

## Interface

- `click.core.Context.__init__(..., completion_case_sensitive: bool | None = None)`
- `click.shell_completion.ShellComplete.__init__(cli: Command, ctx_args: cabc.MutableMapping[str, t.Any], prog_name: str, complete_var: str, completion_case_sensitive: bool = True)`

## Requirements

1. Context and ShellComplete must default their completion case sensitivity configuration to True.
2. Context must accept the completion_case_sensitive parameter during initialization, and ShellComplete must accept completion_case_sensitive as a parameter in its constructor.
3. When completion_case_sensitive is set to False, ShellComplete.get_completions must match incomplete tokens against candidate completion items case-insensitively, returning items with differing case prefixes.
4. When completion_case_sensitive is True, ShellComplete.get_completions must perform exact case-sensitive prefix matching between the incomplete token and candidate completion items.
5. ShellComplete subclasses including BashComplete, ZshComplete, FishComplete, and PowerShellComplete must accept the completion_case_sensitive parameter in their constructors.

## Examples

Case-insensitive completion in ShellComplete

```python
import click
from click.shell_completion import ShellComplete
@click.group()
def cli(): pass
@cli.command(name="FOO")
def foo(): pass
completer = ShellComplete(cli, {}, "prog", "_PROG_COMPLETE", completion_case_sensitive=False)
items = completer.get_completions(["f"], "f")
assert any(item.value == "FOO" for item in items)
```

## Out of scope

- Unchanged: default case-sensitive matching behavior when completion_case_sensitive is True.
- Modifying standard argument parsing or option validation to be case-insensitive.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
