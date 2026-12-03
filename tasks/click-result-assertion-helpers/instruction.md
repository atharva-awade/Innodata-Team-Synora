# Add assertion helper methods to Result

I frequently use the `Result` object to verify the output and exit codes of my CLI commands. Currently, I have to write repetitive conditional checks to inspect these fields, which makes my test code feel unnecessarily verbose. It would be much more convenient if the `Result` class provided built-in assertion helper methods to handle these common verification tasks directly.

## What to build

Introduce fluent assertion helper methods on the Result class for verifying exit codes and output content.

## Interface

- `click.testing.Result.assert_exit_code(self, code: int) -> Result`
- `click.testing.Result.assert_output(self, text: str) -> Result`
- `click.testing.Result.assert_success(self) -> Result`

## Requirements

1. assert_exit_code(code) must raise an AssertionError if self.exit_code does not equal the expected code, and the exception message must include both the expected and actual exit code.
2. assert_exit_code(code) must return self when the assertion passes.
3. assert_output(text) must raise an AssertionError if the expected text is not contained within self.output, and the exception message must display the actual output.
4. assert_success() must raise an AssertionError if self.exit_code is not equal to zero.
5. When an exception was captured during command invocation, assertion failure messages must include the exception details.
6. Assertion helper methods must not mutate any existing attributes of Result or alter existing behavior when assertions pass.

## Examples

Testing exit code and output

```python
runner = CliRunner(); result = runner.invoke(cli, ['--help']); result.assert_exit_code(0); result.assert_output('Usage:')
```

## Out of scope

- Unchanged: Manual assertions and existing properties of Result remain fully supported and unmodified.
- Complex regular expression or pattern matching for output assertions is out of scope.
- Custom assertion error subclasses other than standard AssertionError are out of scope.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
