# Allow custom confirmation labels in confirm()

I am currently building a localized CLI tool, but I’ve run into a roadblock because the `confirm()` function forces English labels like "Yes" and "No" on the user. It is awkward to have a fully translated interface that suddenly defaults to English for basic confirmation prompts. I would like to be able to pass custom `yes_text` and `no_text` parameters to the function so I can match the language and terminology of my specific application.

## What to build

Add optional yes_text and no_text parameters to click.confirm to customize confirmation prompt validation and default hints.

## Interface

- `click.confirm(text: str, default: bool | None = False, abort: bool = False, prompt_suffix: str = ": ", show_default: bool = True, err: bool = False, yes_text: str | None = None, no_text: str | None = None) -> bool`

## Requirements

1. When yes_text and no_text are not provided or set to None, click.confirm must accept standard English affirmative values ('y', 'yes') and negative values ('n', 'no') with exact backwards compatibility.
2. When yes_text and no_text are provided as strings, click.confirm must validate user input against those custom strings case-insensitively.
3. When show_default is True and custom yes_text and no_text are provided, click.confirm must format the prompt default hint using the provided yes_text and no_text values.
4. When default is None and custom yes_text and no_text are provided, click.confirm must render the default hint preview combining yes_text and no_text.
5. When default is True and custom yes_text and no_text are provided, click.confirm must capitalize the affirmative custom label in the default hint preview.
6. When default is False and custom yes_text and no_text are provided, click.confirm must capitalize the negative custom label in the default hint preview.

## Examples

Custom Spanish confirmation prompt

```python
import click; click.confirm('Continuar?', yes_text='s', no_text='n')
```

## Out of scope

- Unchanged: Default confirmation behavior and prompt formatting without custom labels remain byte-for-byte identical.
- Automatic translation of confirmation labels via gettext translation catalogues is out of scope.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
