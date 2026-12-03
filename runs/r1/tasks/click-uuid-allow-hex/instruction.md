# Configurable hex string support in UUID parameter conversion

I am currently working with external systems that provide UUIDs as compact 32-character hex strings without hyphens. Click’s `UUIDParameterType` currently forces a strict format, which requires me to manually pre-process these IDs before passing them to the command. I would like to see an `allow_hex` parameter added to `UUIDParameterType` so that these unhyphenated strings are accepted automatically.

## What to build

Add an allow_hex parameter to UUIDParameterType to support 32-character hex strings without hyphens.

## Interface

- `click.types.UUIDParameterType.__init__(self, allow_hex: bool = False) -> None`
- `click.types.UUIDParameterType.convert(self, value: uuid.UUID | str, param: Parameter | None, ctx: Context | None) -> uuid.UUID`

## Requirements

1. UUIDParameterType.__init__ must accept an allow_hex keyword argument defaulting to False.
2. When allow_hex is False, UUIDParameterType.convert must reject 32-character hex strings without hyphens by calling fail with the exact message "{value!r} is not a valid UUID."
3. When allow_hex is True, UUIDParameterType.convert must accept 32-character hexadecimal strings without hyphens and return the corresponding uuid.UUID instance.
4. When allow_hex is True, UUIDParameterType.convert must continue to accept standard hyphenated UUID strings and uuid.UUID objects correctly.
5. When allow_hex is True, UUIDParameterType.convert must reject invalid strings that are not 32-character hex or valid UUIDs by calling fail with the exact message "{value!r} is not a valid UUID."

## Examples

Using UUIDParameterType with allow_hex=True

```python
import click
uuid_type = click.UUIDParameterType(allow_hex=True)
result = uuid_type.convert("12345678123456781234567812345678", None, None)
print(result)
```

Default strict validation rejecting non-hyphenated hex

```python
import click
uuid_type = click.UUIDParameterType()
uuid_type.convert("12345678123456781234567812345678", None, None)
```

## Out of scope

- Unchanged: Default UUID constant instance continues to use allow_hex=False.
- Out of scope: Adding automatic hex parsing to other parameter types.
- Out of scope: Supporting arbitrary length hex strings without hyphens other than standard 32-character UUID hex representation.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
