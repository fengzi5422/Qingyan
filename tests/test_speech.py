import numpy as np
import pytest

from qingyan.model import MODELS, install
from qingyan.speech import Engine, load_wav, segments, voiced


def test_quiet_or_too_short_audio_ignored():
    assert not voiced(np.zeros(16000, dtype=np.float32), 16000)
    assert not voiced(np.ones(800, dtype=np.float32), 16000)
    assert voiced(np.sin(np.arange(24000) * 0.1) * 0.1, 48000)


def test_soft_voice_gain_preserves_silence_and_avoids_clipping():
    from qingyan.speech import prepare

    x = np.zeros(16000, np.float32)
    x[4000:9000] = 0.0008 * np.sin(np.arange(5000) * 0.2)
    assert voiced(x, 16000)
    assert np.max(prepare(x, 16000)) > 0.005
    x[4200] = 0.99
    assert np.max(prepare(x, 16000)) <= 1
    assert not voiced(np.random.default_rng(33).normal(0, 0.0006, len(x)), 16000)
    assert not voiced(np.full(16000, 0.0007), 16000)


def test_long_audio_cut_at_silence_without_dropping_samples():
    samples = np.ones(35000, dtype=np.float32)
    samples[16000:16500] = 0
    parts = list(segments(samples, 1000))
    assert 16000 <= len(parts[0]) <= 16500
    assert max(map(len, parts)) <= 20000
    np.testing.assert_array_equal(np.concatenate(parts), samples)


def test_corrupt_download_does_not_install(tmp_path):
    archive = tmp_path / "bad.tar.bz2"
    archive.write_bytes(b"broken")
    with pytest.raises(ValueError, match="SHA256"):
        install(archive, tmp_path / "dest")
    assert not (tmp_path / "dest" / "model.int8.onnx").exists()


@pytest.mark.model
def test_recognize_official_samples():
    if not (MODELS / "model.int8.onnx").exists():
        pytest.skip("run setup.cmd to install model")
    engine = Engine("auto")
    zh = engine.decode(*load_wav(MODELS / "test_wavs/zh.wav"))
    en = engine.decode(*load_wav(MODELS / "test_wavs/en.wav"))
    assert "时间早上9点至下午5点" in zh
    assert "tribal chieftain" in en.lower() and "50" in en
    assert engine.decode(np.zeros(32000, dtype=np.float32), 16000) == ""
    audio, rate = load_wav(MODELS / "test_wavs/zh.wav")
    for native_rate in [44100, 48000]:
        mic = np.interp(np.arange(0, len(audio), rate / native_rate), np.arange(len(audio)), audio)
        assert "早上9点" in engine.decode(mic, native_rate)


def test_enhanced_speech_gate_and_native_rate():
    from types import SimpleNamespace

    calls = []

    class Fake:
        def __init__(self, response):
            self.response = response

        def create_stream(self):
            return SimpleNamespace(accept_waveform=lambda rate, x: calls.append((rate, len(x))))

        def decode_stream(self, stream):
            stream.result = SimpleNamespace(text=self.response, event="Speech")

    engine = Engine.__new__(Engine)
    engine.enhanced = True
    engine.recognizer = Fake("。")
    samples = np.sin(np.arange(48000) * 0.06) * 0.2
    assert engine.decode(samples, 48000) == ""
    assert len(calls) == 1
    engine.recognizer.response = "识别结果"
    assert engine.decode(samples, 48000) == "识别结果"
    assert calls[-1] == (16000, 16000)
    assert engine.decode(np.zeros(48000), 48000) == ""
    assert len(calls) == 2


def test_device_error_does_not_retain_audio():
    from qingyan.speech import Recorder

    class DisconnectedDevice:
        closed = False

        def stop(self):
            raise OSError("lost device")

        def close(self):
            self.closed = True

    recorder = Recorder()
    recorder.stream = device = DisconnectedDevice()
    recorder.samples = [np.ones(1024, dtype=np.float32)]
    with pytest.raises(OSError):
        recorder.stop()
    assert device.closed and recorder.stream is None
    assert not recorder.samples
