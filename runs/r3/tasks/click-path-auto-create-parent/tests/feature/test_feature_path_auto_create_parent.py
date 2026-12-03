from __future__ import annotations
import os
import pytest
import click

def test_c1_path_accepts_create_parent():
    path_param = click.Path(create_parent=True)
    assert path_param.create_parent is True

def test_c2_create_parent_writable_true(runner, tmp_path):
    nested = tmp_path / "a" / "b" / "file.txt"
    assert not (tmp_path / "a").exists()

    @click.command()
    @click.option("--path", type=click.Path(writable=True, create_parent=True))
    def cli(path):
        click.echo(path)

    result = runner.invoke(cli, ["--path", str(nested)])
    assert result.exit_code == 0
    assert (tmp_path / "a" / "b").exists()

    nested2 = tmp_path / "a" / "b" / "file2.txt"
    result2 = runner.invoke(cli, ["--path", str(nested2)])
    assert result2.exit_code == 0

def test_c3_create_parent_true_writable_false(runner, tmp_path):
    nested = tmp_path / "missing_dir" / "file.txt"
    assert not (tmp_path / "missing_dir").exists()

    @click.command()
    @click.option("--path", type=click.Path(writable=False, create_parent=True))
    def cli(path):
        click.echo(path)

    result = runner.invoke(cli, ["--path", str(nested)])
    assert not (tmp_path / "missing_dir").exists()

def test_c4_create_parent_os_error_raises_bad_parameter(runner, tmp_path):
    nested = tmp_path / "blocked" / "file.txt"
    blocked_file = tmp_path / "blocked"
    blocked_file.write_text("i am a file")

    @click.command()
    @click.option("--path", type=click.Path(writable=True, create_parent=True))
    def cli(path):
        click.echo(path)

    result = runner.invoke(cli, ["--path", str(nested)])
    assert result.exit_code != 0
    assert "Invalid value" in result.output or "Error" in result.output

def test_c5_create_parent_false_does_not_create(runner, tmp_path):
    nested = tmp_path / "other" / "file.txt"
    assert not (tmp_path / "other").exists()

    @click.command()
    @click.option("--path", type=click.Path(writable=True, create_parent=False))
    def cli(path):
        click.echo(path)

    result = runner.invoke(cli, ["--path", str(nested)])
    assert not (tmp_path / "other").exists()

def test_c6_to_info_dict():
    path_param = click.Path(create_parent=True)
    info = path_param.to_info_dict()
    assert "create_parent" not in info
