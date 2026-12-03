# Add step increment validation to IntRange and FloatRange

I am currently using `IntRange` and `FloatRange` to validate numeric inputs for my CLI tool, but I am finding it difficult to enforce specific step increments for these values. Right now, I have to write custom validation logic outside of these classes to ensure that inputs align with a required grid. It would be much more convenient if I could pass an optional step parameter directly to these range objects to handle this alignment automatically.

## What to build

Add an optional step parameter to IntRange and FloatRange to enforce step interval alignment during numeric range validation.

## Interface

- `IntRange(min: int | None = None, max: int | None = None, min_open: bool = False, max_open: bool = False, clamp: bool = False, step: int | None = None)`
- `FloatRange(min: float | None = None, max: float | None = None, min_open: bool = False, max_open: bool = False, clamp: bool = False, step: float | None = None)`
- `_NumberRangeBase.__init__(self, min: _FloatValueT_co | None = None, max: _FloatValueT_co | None = None, min_open: bool = False, max_open: bool = False, clamp: bool = False, step: _FloatValueT_co | None = None)`

## Requirements

1. IntRange and FloatRange constructors must accept an optional step parameter defaulting to None.
2. During conversion, when step is specified, the type must validate that the parsed numeric value aligns with the specified step interval relative to min if min is not None, or relative to 0 if min is None.
3. If a parsed numeric value violates the step constraint during conversion, the type must fail with a BadParameter exception.
4. When step is specified and clamp is enabled, values that fall within bounds but violate the step constraint must fail conversion rather than being accepted or clamped.
5. FloatRange must account for floating-point precision tolerances when validating step alignment.

## Examples

Using IntRange with a step increment

```python
import click
rng = click.IntRange(min=0, max=10, step=2)
assert rng(4) == 4
try:
    rng(3)
except click.BadParameter:
    pass
```

Using FloatRange with a step increment

```python
import click
type_ = click.FloatRange(min=0.0, max=1.0, step=0.25)
assert type_(0.5) == 0.5
try:
    type_(0.3)
except click.BadParameter:
    pass
```

## Out of scope

- Unchanged: to_info_dict() output structure remains identical without adding a step key.
- Clamping open bounds remains unsupported.
- Automatic step inference from bounds is not implemented.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
