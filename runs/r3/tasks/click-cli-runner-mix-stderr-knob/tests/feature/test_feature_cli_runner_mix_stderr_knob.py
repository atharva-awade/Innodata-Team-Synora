def test_c1_mix_stderr_init_default_and_attribute():
    from click.testing import CliRunner
    r1 = CliRunner()
    assert r1.mix_stderr is False
    r2 = CliRunner(mix_stderr=False)
    assert r2.mix_stderr is False
    r3 = CliRunner(mix_stderr=True)
    assert r3.mix_stderr is True

def test_c2_mix_stderr_true_merges_stderr_into_stdout():
    from click.testing import CliRunner
    import click
    @click.command()
    def cli():
        click.echo("out msg")
        click.echo("err msg", err=True)
    r = CliRunner(mix_stderr=True)
    result = r.invoke(cli)
    assert "out msg" in result.stdout
    assert "err msg" in result.stdout

def test_c3_mix_stderr_false_keeps_streams_separate():
    from click.testing import CliRunner
    import click
    @click.command()
    def cli():
        click.echo("out msg")
        click.echo("err msg", err=True)
    r = CliRunner(mix_stderr=False)
    result = r.invoke(cli)
    assert "out msg" in result.stdout
    assert "err msg" not in result.stdout
    assert "err msg" in result.stderr

def test_c4_mix_stderr_true_retains_independent_stderr():
    from click.testing import CliRunner
    import click
    @click.command()
    def cli():
        click.echo("out msg")
        click.echo("err msg", err=True)
    r = CliRunner(mix_stderr=True)
    result = r.invoke(cli)
    assert "out msg" in result.stdout
    assert "err msg" in result.stdout
    assert "err msg" in result.stderr

def test_c5_mix_stderr_true_capture_fd_mixes_stderr_and_retains_stderr():
    from click.testing import CliRunner
    import click
    @click.command()
    def cli():
        click.echo("out msg")
        click.echo("err msg", err=True)
    r = CliRunner(mix_stderr=True, capture="fd")
    result = r.invoke(cli)
    assert "out msg" in result.stdout
    assert "err msg" in result.stdout
    assert "err msg" in result.stderr
