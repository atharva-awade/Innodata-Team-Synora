from __future__ import annotations
import os
import pytest
import click

def test_guard_path_option(runner, tmp_path):
    @click.command()
    @click.option("-O", type=click.Path(file_okay=False, exists=True, writable=True))
    def write_to_dir(o):
        with open(os.path.join(o, "foo.txt"), "wb") as f:
            f.write(b"meh\n")

    test_dir = tmp_path / "test"
    test_dir.mkdir()

    result = runner.invoke(write_to_dir, ["-O", str(test_dir)])
    assert not result.exception

    with open(test_dir / "foo.txt", "rb") as f:
        assert f.read() == b"meh\n"


def test_guard_path_defaults():
    path_param = click.Path()
    assert path_param.exists is False
    assert path_param.file_okay is True
    assert path_param.dir_okay is True
    assert path_param.writable is False
    assert path_param.readable is True
