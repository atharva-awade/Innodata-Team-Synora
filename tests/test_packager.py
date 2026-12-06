import json
import tomllib

import pytest

from synora.harbor.images import BuildProxy
from synora.harbor.packager import render_dockerfile, write_task
from synora.models import Clause, Contract, TaskBundle, TestFile
from synora.target import CLICK


def bundle() -> TaskBundle:
    return TaskBundle(
        contract=Contract(
            slug="demo-feature",
            title="Demo feature",
            axis="parsing-rules",
            summary="A demo.",
            clauses=[Clause(id="C1", text="It works.")],
        ),
        instruction="# Demo\n",
        patch="diff --git a/x b/x\n",
        feature_tests=[TestFile(name="test_feature_demo.py", content="def test_x():\n    pass\n")],
        fail_to_pass=["tests/test_feature_demo.py::test_x"],
        pass_to_pass=["tests/test_basic.py::test_basic_functionality"],
    )


def test_package_layout(tmp_path):
    root = write_task(bundle(), CLICK, tmp_path)
    expected = {
        "instruction.md",
        "task.toml",
        "contract.json",
        "environment/Dockerfile",
        "solution/feature.patch",
        "solution/solve.sh",
        "tests/test.sh",
        "tests/grade.py",
        "tests/synora_report.py",
        "tests/feature/test_feature_demo.py",
        "tests/fail_to_pass.json",
        "tests/pass_to_pass.json",
    }
    written = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert written == expected
    assert json.loads((root / "tests/fail_to_pass.json").read_text()) == [
        "tests/test_feature_demo.py::test_x"
    ]


def test_task_toml_records_the_base_commit(tmp_path):
    root = write_task(bundle(), CLICK, tmp_path)
    config = tomllib.loads((root / "task.toml").read_text())
    assert config["metadata"]["base_commit"] == CLICK.commit
    assert len(config["metadata"]["base_commit"]) == 40
    assert config["verifier"]["environment_mode"] == "separate"
    assert config["verifier"]["network_mode"] == "no-network"
    assert config["agent"]["user"] == "agent"
    assert config["artifacts"] == ["/app/src"]


def test_dockerfile_pins_image_and_commit():
    dockerfile = render_dockerfile(CLICK)
    assert "@sha256:" in dockerfile.splitlines()[1]
    assert CLICK.commit in dockerfile
    # One system package, the pager click's own tests run; nothing proxy-specific.
    assert "apt-get install -y -qq --no-install-recommends less" in dockerfile
    assert "build-ca" not in dockerfile and "https://deb.debian.org" not in dockerfile


def test_task_needs_a_feature_test(tmp_path):
    empty = bundle()
    empty.fail_to_pass = []
    with pytest.raises(ValueError):
        write_task(empty, CLICK, tmp_path)


def test_build_proxy_injects_after_from(tmp_path):
    ca = tmp_path / "ca.pem"
    ca.write_text("cert")
    proxy = BuildProxy(url="http://proxy:3128", ca_bundle=ca, no_proxy="pypi.org")
    lines = proxy.inject(render_dockerfile(CLICK)).splitlines()
    from_index = next(i for i, line in enumerate(lines) if line.startswith("FROM "))
    assert lines[from_index + 1].startswith("COPY build-ca.pem")
