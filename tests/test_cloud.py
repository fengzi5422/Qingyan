import io
import sys
import wave

import numpy as np
import pytest

from qingyan import cloud


@pytest.fixture
def option():
    return cloud.Option(cloud.MODELS[1], "fake-test-value", True)


def test_settings_explicit_and_protected(tmp_path, option):
    path = tmp_path / "cloud.bin"
    assert cloud.read(path) is None
    for bad in ("", "key\r\ninjection", "a b"):
        with pytest.raises(ValueError):
            cloud.Option(cloud.MODELS[0], bad, False)
    with pytest.raises(ValueError):
        cloud.Option("unlisted", option.key, False)
    assert option.key not in repr(option)
    if sys.platform != "win32":
        pytest.skip()
    cloud.save(path, option)
    assert option.key.encode() not in path.read_bytes()
    assert cloud.read(path) == option
    path.write_bytes(b"broken")
    assert cloud.read(path) is None
    cloud.save(path, None)
    assert not path.exists()


def test_post_only_after_voice_without_redirect_or_secret_leak(monkeypatch, option):
    calls = []

    class Mock:
        status = 200

        def __init__(self, host, timeout):
            assert host == "api.siliconflow.cn" and timeout <= 30

        def request(self, method, url, body, headers):
            calls.append(method)
            assert method == "POST" and url == "/v1/audio/transcriptions"
            assert headers["Authorization"] == "Bearer " + option.key
            assert option.key.encode() not in body and option.model.encode() in body
            assert b'name="file"' in body and b'name="model"' in body
            with wave.open(io.BytesIO(body[body.index(b"RIFF") :])) as wav:
                assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 16000)
                assert wav.getnframes() == 16000

        def getresponse(self):
            return self

        def read(self, n):
            return b'{"text":"<|zh|> ok"}'

        def close(self):
            pass

    monkeypatch.setattr(cloud, "HTTPSConnection", Mock)
    x = np.sin(np.arange(48000) * 0.04) * 0.1
    for samples in (np.zeros_like(x), x[:500]):
        assert not cloud.transcribe(option, samples, 48000, lambda: True)
    assert not cloud.transcribe(option, x, 48000, lambda: False)
    assert not calls
    assert cloud.transcribe(option, x, 48000, lambda: True) == "ok"
    Mock.status = 307
    with pytest.raises(cloud.Unavailable) as err:
        cloud.transcribe(option, x, 48000, lambda: True)
    assert option.key not in str(err.value)
    assert calls == ["POST", "POST"]
