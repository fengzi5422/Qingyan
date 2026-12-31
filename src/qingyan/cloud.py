"""User-selected SiliconFlow transcription. Never send editor, window or clipboard data."""

import ctypes
import io
import json
import secrets
import wave
from dataclasses import dataclass, field
from http.client import HTTPException, HTTPSConnection

import numpy as np

from . import frontend
from .speech import prepare, voiced

MODELS = ("FunAudioLLM/SenseVoiceSmall", "TeleAI/TeleSpeechASR")


DEFAULT = MODELS[1]


class Unavailable(Exception):
    pass


@dataclass(frozen=True)
class Option:
    model: str
    key: str = field(repr=False)
    fallback: bool = False

    def __post_init__(self):
        if (
            self.model not in MODELS
            or not isinstance(self.key, str)
            or not (1 <= len(self.key) <= 512 and all(33 <= ord(c) <= 126 for c in self.key))
            or type(self.fallback) is not bool
        ):
            raise ValueError("请检查 API Key 和模型")


class Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("pointer", ctypes.c_void_p)]


def protect(data, decrypt=False):
    buf = ctypes.create_string_buffer(data)
    src = Blob(len(data), ctypes.addressof(buf))
    out = Blob()
    lib = ctypes.windll.crypt32
    fn = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):
        raise OSError("系统凭据服务不可用")
    try:
        return ctypes.string_at(out.pointer, out.size)
    finally:
        ctypes.memset(out.pointer, 0, out.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out.pointer))


def save(path, option):
    if option is None:
        path.unlink(missing_ok=True)
        return
    encrypted = protect(json.dumps([option.model, option.key, option.fallback]).encode())
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(encrypted)
    tmp.replace(path)


def read(path):
    try:
        return Option(*json.loads(protect(path.read_bytes(), True)))
    except (OSError, ValueError, TypeError):
        return None


def multipart(option, x, rate):
    if rate != 16000:
        x = np.interp(np.arange(0, len(x), rate / 16000), np.arange(len(x)), x)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes((np.clip(x, -1, 1) * 32767).round().astype("<i2").tobytes())
    boundary = secrets.token_hex(20)
    header = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n'
        f'{option.model}\r\n--{boundary}\r\nContent-Disposition: form-data; name="file"; '
        'filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n'
    )
    return boundary, header.encode() + output.getvalue() + f"\r\n--{boundary}--\r\n".encode()


def transcribe(option, x, rate, valid):
    if not valid() or not voiced(x, rate):
        return ""
    audio = prepare(frontend.mono16(x, rate), 16000)
    if frontend.pure_laughter(audio) or not valid():
        return ""
    boundary, body = multipart(option, audio, 16000)
    connection = HTTPSConnection("api.siliconflow.cn", timeout=20)
    try:
        if not valid():
            return ""
        connection.request(
            "POST",
            "/v1/audio/transcriptions",
            body,
            {
                "Authorization": "Bearer " + option.key,
                "Content-Type": "multipart/form-data; boundary=" + boundary,
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise Unavailable()
        data = response.read(65537)
        if len(data) > 65536:
            raise Unavailable()
        text = json.loads(data)["text"]
        if not isinstance(text, str):
            raise Unavailable()
        return frontend.words(text) if valid() else ""
    except (OSError, HTTPException, ValueError, KeyError, TypeError, Unavailable):
        raise Unavailable("硅基流动不可用，请检查网络、密钥或余额") from None
    finally:
        connection.close()
