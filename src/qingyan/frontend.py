"""Local 16 kHz microphone processing. Keep uncertain speech, even when mixed with laughter."""

import re
from functools import lru_cache

import numpy as np

from .core import clean_text
from .model import TAGGER, tagged_assets

RATE = 16000
HOP = 256
WINDOW = np.sin(np.pi * (np.arange(2 * HOP) + 0.5) / (2 * HOP)).astype(np.float32)


def mono16(x, rate):
    if rate == RATE:
        return np.asarray(x, dtype=np.float32)
    if rate > RATE:
        # Suppress frequencies above the destination Nyquist limit before decimation.
        radius = int(np.ceil(10 * rate / RATE))
        kernel = np.sinc(np.arange(-radius, radius + 1) * 14500 / rate) * np.hanning(2 * radius + 1)
        x = np.convolve(x, (kernel / kernel.sum()).astype(np.float32), mode="same")
    return np.interp(np.arange(0, len(x), rate / RATE), np.arange(len(x)), x).astype(np.float32)


def levels(x, rate):
    frame = max(1, rate // 50)
    frames = x[: len(x) // frame * frame].reshape(-1, frame)
    return np.sort(np.mean(frames**2, axis=1))


def voiced(x, rate):
    if len(x) < rate * 0.15:
        return False
    power = levels(x, rate)
    floor = power[len(power) // 5]
    # Small changes in stationary broadband noise should not open the gate.
    if power[-4] < 1.8 * floor and np.max(np.abs(x)) ** 2 > 9 * floor:
        return False
    threshold = np.clip(5.76 * floor, (5 / 32768) ** 2, (50 / 32768) ** 2)
    return bool(power[-4] > threshold)


def denoise(x):
    """Only reduce a measurable, stable floor. 50% overlap with a sine window."""
    power = levels(x, RATE)
    if len(power) < 20:
        return x
    low, mid, high = power[[len(power) * i // 100 for i in (5, 15, 90)]]
    if low < (4 / 32768) ** 2 or mid > 1.25 * low or low < 0.004 * high or high < 1.8 * mid:
        return x
    padded = np.pad(x, (HOP, HOP + (-len(x)) % HOP))
    frames = np.lib.stride_tricks.sliding_window_view(padded, 2 * HOP)[::HOP]
    spectrum = np.fft.rfft(frames * WINDOW)
    energy = np.abs(spectrum) ** 2
    # Use the quietest eighth of full frames to estimate noise per frequency.
    quiet = (
        np.argsort(np.sum((frames[1:-1] * WINDOW) ** 2, axis=1), kind="stable")[
            : max(1, (len(frames) - 2) // 8)
        ]
        + 1
    )
    noise = energy[quiet].mean(axis=0)
    ratio = energy / (energy + 2 * noise + 1e-12)
    out = np.fft.irfft(spectrum * np.maximum(ratio, 0.30)) * WINDOW
    result = (out[:-1, HOP:] + out[1:, :HOP]).ravel()[: len(x)]
    return np.clip(result, -1, 1).astype(np.float32)


def prepare(x, rate):
    if len(x) == 0:
        return x
    if rate == RATE:
        x = denoise(x)
    # A single release click should not disable gain on a soft word.
    power = levels(x, rate)
    if len(power) < 4:
        return x
    rms = float(np.sqrt(np.mean(power[:-1])))
    if not rms or rms >= 0.012:
        return x
    gain = min(48.0, 0.012 / rms)
    peak = float(np.max(np.abs(x)))
    if peak * gain <= 0.95:
        return x * gain
    # Soft knee above 85% of full scale, leaving low-level samples linear.
    y = x * gain
    hot = np.abs(y) > 0.85
    y[hot] = np.sign(y[hot]) * (0.85 + 0.14 * np.tanh((np.abs(y[hot]) - 0.85) / 0.14))
    return y


@lru_cache(maxsize=1)
def tagger():
    import sherpa_onnx as s

    if not tagged_assets():
        return None
    model = s.AudioTaggingModelConfig(ced=str(TAGGER / "model.int8.onnx"), num_threads=2)
    return s.AudioTagging(s.AudioTaggingConfig(model, str(TAGGER / "class_labels_indices.csv"), 32))


def only_laugh(scores):
    # AudioSet speech, conversation, narration, whispering and six laughter classes.
    voice = max(scores.get(i, 0) for i in (0, 1, 2, 3, 4, 5, 15))
    laugh = max(scores.get(i, 0) for i in range(16, 22))
    return voice < 0.36 and laugh >= 0.12 and laugh > 0.9 * voice


def laugh_window(x):
    try:
        model = tagger()
        if model is None:
            return False
        stream = model.create_stream()
        stream.accept_waveform(RATE, np.ascontiguousarray(x, dtype=np.float32))
        return only_laugh({event.index: event.prob for event in model.compute(stream)})
    except (OSError, RuntimeError):
        return False


def pure_laughter(x):
    # Very short clips can contain fewer frames than the CED patch embedding accepts.
    if len(x) < 5120:
        return False
    # CED accepts up to 10 s. Require agreement on every part including the tail.
    count = (len(x) + 9 * RATE - 1) // (9 * RATE)
    return count > 0 and all(
        laugh_window(x[i * len(x) // count : (i + 1) * len(x) // count]) for i in range(count)
    )


def words(raw):
    text = clean_text(raw)
    compact = "".join(c for c in text if c.isalnum()).lower()
    if not compact or re.fullmatch(r"[哈呵嘻嘿]{3,}|(?:ha|he|hi){3,}", compact):
        return ""
    if re.fullmatch(
        r"[\[【（(](?:笑声|笑聲|大笑|笑|laughter|laughing)[\]】）)]\s*[。.!！]?",
        text,
        re.IGNORECASE,
    ):
        return ""
    return text
