from pathlib import Path

from synora.harbor.images import BuildProxy


def test_inject_puts_proxy_block_right_after_from():
    proxy = BuildProxy(url="http://proxy:3128", ca_bundle=Path("ca.pem"), no_proxy="localhost")
    out = proxy.inject("# syntax\nFROM python:3.12\nRUN echo hi\n").splitlines()
    assert out[:3] == [
        "# syntax",
        "FROM python:3.12",
        "COPY build-ca.pem /usr/local/share/synora-build-ca.pem",
    ]
    assert out[-1] == "RUN echo hi"
    assert not any("PROXY" in line for line in out)
    assert any("NODE_EXTRA_CA_CERTS" in line for line in out)
    assert proxy.build_args()["https_proxy"] == "http://proxy:3128"


def test_from_env_needs_both_proxy_and_an_existing_bundle(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNORA_BUILD_PROXY", "http://proxy:3128")
    monkeypatch.setenv("SYNORA_BUILD_CA_BUNDLE", str(tmp_path / "missing.pem"))
    assert BuildProxy.from_env() is None
    bundle = tmp_path / "ca.pem"
    bundle.write_text("cert", encoding="utf-8")
    monkeypatch.setenv("SYNORA_BUILD_CA_BUNDLE", str(bundle))
    assert BuildProxy.from_env().ca_bundle == bundle
