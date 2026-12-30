import hashlib
from io import BytesIO

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from tools.model_release import package, sign

from qingyan import packs, updates


@pytest.fixture
def setup(tmp_path, monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    monkeypatch.setattr(packs, "public_key", key.public_key)
    (tmp_path / "model.int8.onnx").write_bytes(b"weights")
    (tmp_path / "tokens.txt").write_bytes(b"tokens")
    path = tmp_path / "test.qymodel"
    package(key, tmp_path, "example-1", path)
    body = path.read_bytes()
    line = f"QYF1|0.7.0|example-1|{len(body)}|{hashlib.sha256(body).hexdigest()}|models-example-1|0.4.0"
    return key, body, line


def test_feed_limits_and_compatibility(setup):
    key, body, line = setup
    feed = updates.parse(sign(key, line))
    assert (
        feed.upgrade
        and feed.compatible
        and feed.url.endswith("/models-example-1/example-1.qymodel")
    )
    assert not updates.parse(sign(key, line.replace("0.4.0", "2.0.0"))).compatible
    for bad in [
        sign(key, line) + b"!",
        sign(key, line).replace(b"example-1", b"example-2"),
        sign(key, line.replace("models-example-1", "../other")),
        sign(key, line.replace("0.7.0", "x")),
        sign(key, line.replace(f"|{len(body)}|", "|9999999999|")),
    ]:
        with pytest.raises(ValueError):
            updates.parse(bad)


class Response(BytesIO):
    def __init__(self, body, status=200, range_value=None):
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Range": range_value}


def test_resume_and_checksum_failure(setup, tmp_path, monkeypatch):
    key, body, line = setup
    store = packs.Store(tmp_path / "store")
    feed = updates.parse(sign(key, line))
    calls = []

    def fetch(url, start):
        calls.append(start)
        if len(calls) == 1:
            return Response(body[:100])
        if len(calls) == 2:
            return Response(body[100:], 206, f"bytes 100-{len(body) - 1}/{len(body)}")
        return Response(body[:-1] + b"!")

    monkeypatch.setattr(updates, "fetch", fetch)
    with pytest.raises(ValueError):
        updates.download(store, feed)
    assert store.installed() == []
    assert updates.download(store, feed) == feed.name
    assert calls == [0, 100] and store.active() == "builtin"
    with pytest.raises(ValueError):
        updates.download(store, feed)
    assert not list(store.root.glob("*.part"))
