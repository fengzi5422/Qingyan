import numpy as np
import pytest

from qingyan import cloud, frontend
from qingyan.speech import prepare, voiced


def test_soft_word_and_impulse_over_background():
    x = np.zeros(16000, np.float32)
    x[3000:11000] = np.sin(np.arange(8000) * 0.15) * 0.00030
    assert voiced(x, 16000)
    x[-1] = 0.98
    result = prepare(x, 16000)
    assert np.max(np.abs(result)) <= 1
    assert result[3500:9000].std() > 0.004
    assert not voiced(np.random.default_rng(309).normal(0, 0.005, 16000), 16000)


def test_stationary_noise_attenuation_and_clean_signal():
    rng = np.random.default_rng(18)
    tone = np.zeros(32000, np.float32)
    tone[7000:26000] = np.sin(np.arange(19000) * 0.115) * 0.11
    x = tone + rng.normal(0, 0.017, len(tone))
    result = prepare(x, 16000)
    assert result.shape == x.shape
    assert np.std(result[800:6200]) < 0.72 * np.std(x[800:6200])
    assert np.std(result[8500:23000]) >= 0.86 * np.std(tone[8500:23000])
    assert np.mean((result - tone) ** 2) < np.mean((x - tone) ** 2)
    np.testing.assert_allclose(prepare(tone, 16000), tone)
    assert np.all(prepare(np.zeros(3000), 16000) == 0)


def test_laughter_requires_low_speech_and_whisper_scores():
    assert frontend.only_laugh({16: 0.65, 0: 0.06})
    assert not frontend.only_laugh({16: 0.65, 0: 0.76})
    assert not frontend.only_laugh({18: 0.82, 15: 0.71})
    assert not frontend.only_laugh({})
    assert not frontend.words("<|zh|>（笑声）")
    assert not frontend.words("[laughter]")
    assert not frontend.words("哈哈，哈哈！")
    assert not frontend.words("。")
    for text in ("笑声", "哈哈镜", "哈哈，今天去哪里", "好", "哈", "ha ha, thanks"):
        assert frontend.words(text) == text


def test_pure_laughter_stops_before_upload(monkeypatch):
    monkeypatch.setattr(frontend, "pure_laughter", lambda x: True)
    monkeypatch.setattr(cloud, "HTTPSConnection", lambda *a, **kw: pytest.fail("上传了笑声"))
    samples = np.sin(np.arange(48000) * 0.1) * 0.1
    assert (
        cloud.transcribe(cloud.Option(cloud.DEFAULT, "dummy"), samples, 48000, lambda: True) == ""
    )


def test_filter_includes_entire_tail(monkeypatch):
    monkeypatch.setattr(frontend, "laugh_window", lambda x: pytest.fail("片段太短"))
    assert not frontend.pure_laughter(np.ones(2400, dtype=np.float32))
    flags = iter([True, False])
    monkeypatch.setattr(frontend, "laugh_window", lambda x: next(flags))
    assert not frontend.pure_laughter(np.ones(160001, dtype=np.float32))


@pytest.mark.model
def test_bundled_tagging_model_with_voice():
    from qingyan.model import MODELS, TAGGER
    from qingyan.speech import load_wav

    if not (MODELS / "model.int8.onnx").exists():
        pytest.skip("run setup.cmd first")
    assert (TAGGER / "model.int8.onnx").is_file()
    x, _ = load_wav(MODELS / "test_wavs/zh.wav")
    assert not frontend.pure_laughter(x)
    assert frontend.tagger() is not None
