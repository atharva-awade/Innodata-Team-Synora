# Add create_parent option to Path parameter type

I frequently use `click.Path` to handle file outputs, but I currently have to write manual boilerplate code to ensure the target directory exists before my command logic runs. It would be much more convenient if `click.Path` could handle this automatically. Please add a `create_parent` option to the parameter type that creates any missing parent directories when `writable` is set to `True`.

## What to build

Add a create_parent boolean parameter to click.Path to automatically create missing parent directories during conversion when writable is enabled.

## Interface

- `click.Path(exists: bool = False, file_okay: bool = True, dir_okay: bool = True, writable: bool = False, readable: bool = True, resolve_path: bool = False, allow_dash: bool = False, path_type: type[_PathT_co] | None = None, executable: bool = False, create_parent: bool = False) -> None`

## Requirements

1. click.Path must accept create_parent: bool = False as a parameter in its __init__ method.
2. When create_parent is True and writable is True, Path.convert must create any missing parent directories of the target path using os.makedirs before checking file system conditions.
3. When create_parent is True and writable is False, Path.convert must not create missing parent directories.
4. When create_parent is True and writable is True, if parent directory creation raises an OSError, Path.convert must fail and raise BadParameter.
5. When create_parent is False, Path.convert must not create any missing parent directories.
6. Path.to_info_dict must not include create_parent or modify existing keys in its returned dictionary.

## Examples

Using create_parent with Path parameter

```python
import click
@click.command()
@click.option('--output', type=click.Path(writable=True, create_parent=True))
def cli(output):
    click.echo(output)
```

Command line usage with nested missing directory

```console
$ python cli.py --output nested/dir/file.txt
nested/dir/file.txt
```

## Out of scope

- Unchanged: to_info_dict() output keys and structure remain identical across all existing types.
- Automatic parent creation when writable is False is out of scope.
- Modifying File parameter type behavior is out of scope.

## Notes

- Existing behaviour that the requirements above do not mention must stay the same.
- The change belongs in the library source under `src/`. Tests and docs are optional.
