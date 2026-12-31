"""CPU recognition. Audio exists in memory only for the duration of a turn."""

import wave
from time import perf_counter

import numpy as np
import sounddevice as sd

from . import frontend
from .frontend import prepare, voiced
from .model import MODELS, digest

LIMIT = 90


def load_wav(path):
    with wave.open(str(path), "rb") as src:
        if (src.getsampwidth(), src.getnchannels()) != (2, 1):
            raise ValueError("需要单声道 16 位 PCM WAV")
        rate = src.getframerate()
        return np.frombuffer(src.readframes(src.getnframes()), "<i2").astype(
            np.float32
        ) / 32768, rate


def segments(samples, rate):
    """Find a quiet 50 ms window before hitting the model's segment limit."""
    while len(samples) > rate * 20:
        frame = rate // 20
        windows = samples[15 * rate : 15 * rate + 100 * frame].reshape(100, frame)
        cut = 15 * rate + int(np.argmin(np.mean(windows**2, axis=1))) * frame + frame // 2
        yield samples[:cut]
        samples = samples[cut:]
    yield samples


class Engine:
    def __init__(self, language, verified_folder=None):
        import sherpa_onnx

        self.enhanced = (
            verified_folder is not None and (verified_folder / "conv_frontend.onnx").is_file()
        )
        if self.enhanced:
            self.recognizer = sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
                conv_frontend=str(verified_folder / "conv_frontend.onnx"),
                encoder=str(verified_folder / "encoder.int8.onnx"),
                decoder=str(verified_folder / "decoder.int8.onnx"),
                tokenizer=str(verified_folder),
                num_threads=4,
                max_new_tokens=128,
                provider="cpu",
            )
            return
        folder = verified_folder or MODELS
        model = folder / "model.int8.onnx"
        tokens = folder / "tokens.txt"
        if not model.is_file() or not tokens.is_file():
            raise FileNotFoundError("需要先运行 setup.cmd 安装模型")
        if verified_folder is None and (
            digest(model) != "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51"
            or digest(tokens) != "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc"
        ):
            raise ValueError("模型文件已损坏，请运行 setup.cmd 重新安装")
        self.recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(model),
            tokens=str(tokens),
            language=language,
            num_threads=4,
            use_itn=True,
            provider="cpu",
        )

    @staticmethod
    def _infer(recognizer, chunk, rate):
        stream = recognizer.create_stream()
        stream.accept_waveform(rate, np.ascontiguousarray(chunk, dtype=np.float32))
        recognizer.decode_stream(stream)
        return frontend.words(stream.result.text)

    def decode(self, samples, rate):
        text = ""
        for chunk in segments(samples, rate):
            if not voiced(chunk, rate):
                continue
            audio = prepare(frontend.mono16(chunk, rate), 16000)
            if frontend.pure_laughter(audio):
                continue
            part = self._infer(self.recognizer, audio, 16000)
            if text and part and text[-1].isascii() and part[0].isascii():
                text += " "
            text += part
        return text


def microphones():
    devices = {}
    for d in sd.query_devices():
        api = sd.query_hostapis(d["hostapi"])["name"]
        if d["max_input_channels"] and api in ("Windows WASAPI", "MME"):
            name = f"{d['name']} · {api.replace('Windows ', '')}"
            devices[name] = d["index"]
    return devices


class Recorder:
    def __init__(self):
        self.stream = None
        self.level = 0.0
        self.samples = []
        self.started = 0.0

    def start(self, device):
        devices = microphones()
        if device and device not in devices:
            raise ValueError("麦克风已断开，请重新选择")
        index = devices.get(device)
        info = sd.query_devices(index, "input")
        self.rate = int(info["default_samplerate"])
        self.samples = []
        self.count = 0
        self.level = 0.0
        self.overflow = False
        self.stream = sd.InputStream(
            device=index,
            channels=1,
            dtype="float32",
            samplerate=self.rate,
            callback=self._receive,
            latency="low",
        )
        try:
            self.stream.start()
            self.started = perf_counter()
        except Exception:
            self.stream.close()
            self.stream = None
            raise

    def _receive(self, data, frames, time, status):
        if status.input_overflow:
            self.overflow = True
        left = self.rate * LIMIT - self.count
        if left <= 0:
            raise sd.CallbackStop
        audio = data[:left, 0].copy()
        self.samples.append(audio)
        self.count += len(audio)
        self.level = min(1.0, float(np.sqrt(np.mean(audio**2))) * 12.0)

    def stop(self):
        stream, self.stream = self.stream, None
        if stream is None:
            return np.empty(0, dtype=np.float32), 16000
        try:
            try:
                stream.stop()
            finally:
                stream.close()
        finally:
            frames, self.samples = self.samples, []
            self.level = 0.0
        return np.concatenate(frames) if frames else np.empty(0, dtype=np.float32), self.rate
