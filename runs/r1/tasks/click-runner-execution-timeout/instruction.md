# Add execution timeout support to CliRunner.invoke

I am currently using `CliRunner.invoke` to test various command-line tools, but some of these commands occasionally hang during execution. When this happens, my entire test suite stalls indefinitely because there is no built-in way to interrupt the process. It would be very helpful to add a timeout parameter to `invoke` so that I can force these hanging commands to fail gracefully after a set duration.

## What to build

Add a timeout parameter to CliRunner.invoke() to interrupt hanging or long-running command tests.

## Interface

- `click.testing.CliRunner.invoke(self, cli: Command, args: str | cabc.Sequence[str] | None = None, input: str | bytes | t.IO[t.Any] | None = None, env: cabc.Mapping[str, str | None] | None = None, catch_exceptions: bool | None = None, color: bool = False, timeout: float | None = None, **extra: t.Any) -> Result`

## Requirements

1. CliRunner.invoke() must accept an optional timeout parameter of type float, int, or None, defaulting to None.
2. If timeout is specified and command execution exceeds the given duration, CliRunner.invoke() must interrupt execution and raise TimeoutError when catch_exceptions is False.
3. If timeout is specified and command execution exceeds the given duration while catch_exceptions is True, CliRunner.invoke() must catch the timeout exception, set Result.exception to TimeoutError, set Result.exit_code to 1, and return the Result.
4. When a timeout occurs, any standard output and standard error produced prior to the timeout must be captured and included in Result.stdout, Result.stderr, and Result.output.
5. If command execution completes before the timeout elapses, CliRunner.invoke() must return the normal Result without raising or recording a timeout error.
6. When timeout is None, CliRunner.invoke() must not enforce any time limits on command execution.

## Examples

Invoking a command with a timeout that times out

```python
import click
from click.testing import CliRunner

@click.command()
def slow():
    import time
    time.sleep(2)

runner = CliRunner()
result = runner.invoke(slow, timeout=0.1)
assert isinstance(result.exception, TimeoutError)
assert result.exit_code == 1
```

Invoking a command that completes within the timeout

```python
import click
from click.testing import CliRunner

@click.command()
def fast():
    click.echo("hello")

runner = CliRunner()
result = runner.invoke(fast, timeout=5.0)
assert result.exit_code == 0
assert result.output == "hello\n"
```

## Out of scope

- Unchanged: Supporting asynchronous command execution or non-blocking invocation interfaces.
- Timeout enforcement for individual Click parameter validation or prompt inputs outside of CliRunner.invoke().
- Configuring a global default timeout on CliRunner instance instantiation.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
