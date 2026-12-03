# Option value splitting via delimiter constructor knob

I frequently need to parse command-line arguments that are passed as comma-separated strings, such as `--tags=api,v1,stable`. Currently, I have to manually split these strings or write custom parameter types, which adds unnecessary boilerplate to my CLI definitions. It would be much more convenient if the `Option` constructor supported a `delimiter` parameter to automatically handle this splitting for me.

## What to build

Add a delimiter parameter to the Option constructor to automatically split string values consumed from the command line.

## Interface

- `click.Option(param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, delimiter=None, **attrs)`

## Requirements

1. Option.__init__ must accept a delimiter parameter accepting a string or None, defaulting to None.
2. When delimiter is specified on an Option, any string value consumed from the command line must be split by the delimiter string into multiple values before type casting.
3. When an option has both delimiter and multiple=True specified, all split parts across occurrences must be accumulated into a tuple of type-cast values.
4. An option without a delimiter must not perform any string splitting on consumed command line values.
5. Non-string values consumed from the command line, such as flag values, must not be split by the delimiter.

## Examples

Using comma-delimited option values

```console
$ python script.py --tag foo,bar,baz
```

## Out of scope

- Unchanged: Environment variables and default map values keep using existing split methods.
- Delimiter splitting for positional arguments is not supported.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
