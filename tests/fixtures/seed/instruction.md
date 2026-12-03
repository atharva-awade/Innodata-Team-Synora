# Add a `Percent` parameter type

Command-line tools often take a share or a ratio as a percentage. Add a
parameter type that accepts a percentage and gives the command a fraction.

## Interface

- `click.Percent()`: a new parameter type, importable from `click` and from
  `click.types`.

## Requirements

1. `Percent` converts `45%` and `45` to `0.45`. Surrounding whitespace, and
   whitespace before the `%` sign, are ignored.
2. Accepted values run from 0 to 100 inclusive. Any other number fails with
   click's usual "Invalid value" usage error and exit code 2.
3. Text that is not a number, including an empty string, fails the same way.
