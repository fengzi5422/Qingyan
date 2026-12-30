"""Verify data-only model packages before passing any paths to the native runtime."""

import base64
import hashlib
import re
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from .core import ROOT, VAR
from .model import digest

APP = "0.6.0"
PUBLIC = ROOT / "updates" / "verify.der"
ENTRIES = {"model.int8.onnx": 1024**3, "tokens.txt": 16 * 1024**2}
MAX_SIZE = sum(ENTRIES.values()) + 2048
QWEN = {
    "conv_frontend.onnx": 1024**3,
    "encoder.int8.onnx": 1024**3,
    "decoder.int8.onnx": 1024**3,
    "vocab.json": 16 * 1024**2,
    "merges.txt": 16 * 1024**2,
    "tokenizer_config.json": 16 * 1024**2,
    "NOTICE.txt": 16 * 1024**2,
}
PROFILES = {"sv1": ("QYM1", "0.4.0", ENTRIES), "qwen1": ("QYM2", "0.6.0", QWEN)}


def public_key():
    return serialization.load_der_public_key(PUBLIC.read_bytes())


def version(s):
    if not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}", s):
        raise ValueError("版本号无效")
    return tuple(map(int, s.split(".")))


def valid_id(name):
    if name == "builtin" or not re.fullmatch("[a-z][a-z0-9-]{0,47}", name):
        raise ValueError("无效的模型标识")
    return name


def envelope(stream):
    sig = stream.readline(1024)
    body = stream.readline(1024)
    if not sig.endswith(b"\n") or not body.endswith(b"\n"):
        raise ValueError("缺少签名")
    try:
        public_key().verify(
            base64.b64decode(sig[:-1], validate=True),
            body[:-1],
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
    except InvalidSignature as exc:
        raise ValueError("签名不匹配") from exc
    return sig + body, body[:-1].decode("ascii").split("|")


def header(stream):
    encoded, fields = envelope(stream)
    magic, name, engine, minimum, *payload = fields
    valid_id(name)
    if engine not in PROFILES:
        raise ValueError("未知引擎")
    format_id, _, entries = PROFILES[engine]
    if magic != format_id or version(minimum) > version(APP) or len(payload) != 2 * len(entries):
        raise ValueError("模型不兼容，请检查应用版本")
    files = {}
    for i, (entry, limit) in enumerate(entries.items()):
        count, sha = payload[2 * i : 2 * i + 2]
        if not 0 < int(count) <= limit or not re.fullmatch("[a-f0-9]{64}", sha):
            raise ValueError("模型清单无效")
        files[entry] = (int(count), sha)
    if sum(pair[0] for pair in files.values()) > MAX_SIZE - 2048:
        raise ValueError("模型包过大")
    return encoded, name, files


class Store:
    def __init__(self, root=VAR / "models"):
        self.root = Path(root)
        self.pointer = self.root / "current.txt"
        self.pending = self.root / "loading.flag"

    def installed(self):
        if not self.root.is_dir():
            return []
        return sorted(
            x.name
            for x in self.root.iterdir()
            if re.fullmatch("[a-z][a-z0-9-]{0,47}", x.name)
            and (x / "manifest").is_file()
            and not x.is_symlink()
        )

    def verify(self, name):
        dest = self.root / valid_id(name)
        if dest.is_symlink():
            raise ValueError("异常模型路径")
        with (dest / "manifest").open("rb") as stream:
            _, identifier, files = header(stream)
            if name != identifier or stream.read(1):
                raise ValueError("模型标识不符")
        if {p.name for p in dest.iterdir()} != set(files) | {"manifest"}:
            raise ValueError("模型目录存在额外文件")
        for entry, (size, sha) in files.items():
            if (dest / entry).is_symlink():
                raise ValueError("异常模型路径")
            if (dest / entry).stat().st_size != size or digest(dest / entry) != sha:
                raise ValueError("模型内容已损坏")
        return dest

    def install(self, stream):
        encoded, name, files = header(stream)
        self.root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.root, prefix=".install-") as tmp:
            stage = Path(tmp) / name
            stage.mkdir()
            (stage / "manifest").write_bytes(encoded)
            for entry, (left, sha) in files.items():
                h = hashlib.sha256()
                with (stage / entry).open("wb") as f:
                    while left:
                        block = stream.read(min(left, 1024**2))
                        if not block:
                            raise ValueError("模型包不完整")
                        f.write(block)
                        h.update(block)
                        left -= len(block)
                if h.hexdigest() != sha:
                    raise ValueError("模型内容已损坏")
            if stream.read(1):
                raise ValueError("存在额外数据")
            dest = self.root / name
            if dest.exists():
                try:
                    self.verify(name)
                except (OSError, ValueError):
                    if name == self.active():
                        raise ValueError("请先切换到内置模型") from None
                    dest.rename(Path(tmp) / ".damaged")
                else:
                    if (dest / "manifest").read_bytes() != encoded:
                        raise ValueError("相同版本不能替换")
                    return name
            stage.rename(dest)
        return name

    def active(self):
        try:
            return valid_id(self.pointer.read_text("ascii"))
        except (ValueError, OSError):
            return "builtin"

    def _save(self, name):
        self.root.mkdir(parents=True, exist_ok=True)
        temp = self.pointer.with_suffix(".tmp")
        temp.write_text(name, encoding="ascii")
        temp.replace(self.pointer)

    def activate(self, name, probe):
        if name == "builtin":
            result = probe(None)
        else:
            folder = self.verify(name)
            self.pending.write_text(name, encoding="ascii")
            try:
                result = probe(folder)
            finally:
                self.pending.unlink(missing_ok=True)
        self._save(name)
        return result

    def load(self, factory):
        name = self.active()
        if name != "builtin":
            try:
                if self.pending.exists():
                    raise ValueError("上次启动中断")
                return self.activate(name, factory)
            except Exception:  # noqa: BLE001 - recover from native loader errors using the bundled model
                self._save("builtin")
                self.pending.unlink(missing_ok=True)
        return factory(None)
