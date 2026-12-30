import hashlib
from io import BytesIO

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from tools.model_release import package, sign

from qingyan import packs


@pytest.fixture
def trusted(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    monkeypatch.setattr(packs, "public_key", key.public_key)
    return key


def source(directory):
    directory.mkdir()
    (directory / "tokens.txt").write_bytes(b"tokens")
    (directory / "model.int8.onnx").write_bytes(b"weights")
    return directory


def test_atomic_install_verify_and_restore(tmp_path, trusted):
    store = packs.Store(tmp_path / "models")
    pack = tmp_path / "test.qymodel"
    package(trusted, source(tmp_path / "input"), "example-1", pack)
    data = pack.read_bytes()
    for bad in (data[:-1], data + b"!", data[:-1] + b"!", b"A" * 9000, b"!" + data[1:]):
        with pytest.raises(ValueError):
            store.install(BytesIO(bad))
        assert store.installed() == []
    assert store.install(BytesIO(data)) == "example-1"
    assert store.installed() == ["example-1"]
    assert store.active() == "builtin"
    with pytest.raises(ValueError):
        store.activate("example-1", lambda folder: (_ for _ in ()).throw(ValueError()))
    assert store.active() == "builtin"
    assert store.activate("example-1", lambda folder: folder.name) == "example-1"
    assert store.active() == "example-1"
    (store.root / "example-1" / "tokens.txt").write_bytes(b"tamper")
    assert store.load(lambda folder: folder.name if folder else "fallback") == "fallback"
    assert store.active() == "builtin"
    assert store.install(BytesIO(data)) == "example-1"
    store.activate("example-1", lambda p: True)
    store.activate("builtin", lambda p: True)
    assert store.active() == "builtin"


def test_reject_engine_path_and_version(tmp_path, trusted):
    store = packs.Store(tmp_path / "models")
    sha = hashlib.sha256(b"a").hexdigest()
    for path, engine, version in [
        ("../bad", "sv1", "0.4.0"),
        ("builtin", "sv1", "0.4.0"),
        ("ok", "bad", "0.4.0"),
        ("ok", "sv1", "9.0.0"),
    ]:
        with pytest.raises(ValueError):
            store.install(
                BytesIO(sign(trusted, f"QYM1|{path}|{engine}|{version}|1|{sha}|1|{sha}") + b"aa")
            )
    assert store.installed() == []
