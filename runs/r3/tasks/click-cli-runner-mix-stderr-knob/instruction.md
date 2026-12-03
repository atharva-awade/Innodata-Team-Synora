# Add mix_stderr constructor parameter to CliRunner

I am currently writing tests for a CLI tool that frequently outputs diagnostic logs and progress bars to stderr. It is quite cumbersome to manually merge these streams or pass extra flags every time I invoke a command through `CliRunner`. I would like to request a `mix_stderr` parameter for the `CliRunner` constructor so that I can configure this behavior once for the entire test suite.

## What to build

Add a mix_stderr boolean parameter to CliRunner to optionally merge standard error into standard output during command invocation.

## Interface

- `click.testing.CliRunner.__init__(self, charset: str = "utf-8", env: cabc.Mapping[str, str | None] | None = None, echo_stdin: bool = False, catch_exceptions: bool = True, capture: CaptureMode = "sys", mix_stderr: bool = False) -> None`
- `click.testing.CliRunner.mix_stderr: bool`

## Requirements

1. CliRunner.__init__ must accept a mix_stderr boolean parameter defaulting to False and assign it to the mix_stderr instance attribute.
2. When CliRunner is initialized with mix_stderr=True, calling CliRunner.invoke must merge standard error writes into standard output, causing Result.stdout to contain both standard output and standard error text.
3. When CliRunner is initialized with mix_stderr=False, calling CliRunner.invoke must keep standard output and standard error separate, ensuring Result.stdout does not contain text written to standard error.
4. When CliRunner is initialized with mix_stderr=True, Result.stderr must still contain the standard error output captured independently.
5. When CliRunner is initialized with mix_stderr=True and capture="fd", CliRunner.invoke must correctly mix file-descriptor level standard error output into standard output.

## Examples

Testing a CLI tool with mix_stderr enabled

```python
from click.testing import CliRunner
import click

@click.command()
def cli():
    click.echo("out message")
    click.echo("err message", err=True)

runner = CliRunner(mix_stderr=True)
result = runner.invoke(cli)
assert "out message" in result.stdout
assert "err message" in result.stdout
```

## Out of scope

- Unchanged: Default behavior of CliRunner when mix_stderr is False.
- Unchanged: to_info_dict() output and existing error messages or help text.
- Adding mix_stderr as a keyword argument to CliRunner.invoke instead of the constructor.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
