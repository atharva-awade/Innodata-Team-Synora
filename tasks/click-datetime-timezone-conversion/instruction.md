# Add timezone conversion support to DateTime parameter type

I frequently use the `DateTime` parameter type to parse user inputs, but I currently have to manually convert these objects to the correct timezone inside every command function. It would be much more convenient if the parameter type could handle this conversion automatically by accepting a timezone argument. Please add support for a `tzinfo` or identifier string parameter so that I can receive localized datetime objects directly from the parser.

## What to build

Allow DateTime parameter type to accept a timezone argument (tzinfo or timezone identifier string) to convert or localize parsed datetime objects.

## Interface

- `click.types.DateTime.__init__(self, formats: cabc.Sequence[str] | None = None, timezone: datetime.tzinfo | str | None = None) -> None`
- `click.types.DateTime.convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> datetime`

## Requirements

1. DateTime.__init__ must accept an optional timezone parameter accepting a datetime.tzinfo object or a string timezone identifier, storing it for use during conversion.
2. When timezone is provided and the parsed datetime object is naive, DateTime.convert must localize the datetime object to that timezone.
3. When timezone is provided and the parsed datetime object is timezone-aware, DateTime.convert must convert the datetime object to the target timezone.
4. When timezone is not specified and remains None, DateTime.convert must return the parsed datetime object with its original timezone awareness.
5. When the input value to DateTime.convert is already a datetime instance, DateTime.convert must apply the configured timezone localization or conversion to it.
6. If an invalid string timezone identifier is passed to timezone, instantiating DateTime or converting a value must raise a lookup error or ValueError.

## Examples

Using DateTime with UTC timezone

```python
import datetime; from click.types import DateTime; dt_type = DateTime(timezone=datetime.timezone.utc); res = dt_type.convert('2023-01-01 12:00:00', None, None); assert res.tzinfo == datetime.timezone.utc
```

Using DateTime with timezone identifier string

```python
from zoneinfo import ZoneInfo; from click.types import DateTime; dt_type = DateTime(timezone='America/New_York'); res = dt_type.convert('2023-01-01 12:00:00', None, None); assert res.tzinfo == ZoneInfo('America/New_York')
```

## Out of scope

- Unchanged: to_info_dict() output remains byte-for-byte identical, with no new keys or modifications.
- Unchanged: Existing format parsing logic and default formats work exactly as before.
- Parsing custom timezone strings embedded directly inside the format string without a configured timezone argument is out of scope.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
