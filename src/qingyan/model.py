"""Install only the data files from the pinned upstream release."""

import hashlib
import shutil
import tarfile
import urllib.request
from pathlib import Path

from .core import ROOT

NAME = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{NAME}.tar.bz2"
SHA = "7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e"
MODELS = ROOT / "models" / NAME
ARCHIVE = MODELS.parent / "sensevoice.tar.bz2"
FILES = {
    "model.int8.onnx",
    "tokens.txt",
    "LICENSE",
    "README.md",
    "test_wavs/zh.wav",
    "test_wavs/en.wav",
}


def digest(path: Path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def install(archive, destination):
    if digest(archive) != SHA:
        raise ValueError("模型压缩包 SHA256 不匹配，请重新下载")
    remaining = FILES.copy()
    with tarfile.open(archive, "r|bz2") as package:
        for entry in package:
            if not entry.isfile() or not entry.name.startswith(NAME + "/"):
                continue
            name = entry.name[len(NAME) + 1 :]
            if name not in remaining:
                continue
            out = destination / name
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".part")
            with package.extractfile(entry) as src, tmp.open("wb") as target:
                shutil.copyfileobj(src, target)
            tmp.replace(out)
            remaining.remove(name)
    if remaining:
        raise ValueError(f"模型包缺少文件 {remaining}")


def setup():
    MODELS.parent.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists() or digest(ARCHIVE) != SHA:
        print("下载离线模型（163 MB）…", flush=True)
        tmp = ARCHIVE.with_suffix(".part")
        with urllib.request.urlopen(URL, timeout=90) as remote, tmp.open("wb") as local:
            shutil.copyfileobj(remote, local, length=1024 * 1024)
        if digest(tmp) != SHA:
            raise ValueError("下载的模型 SHA256 不匹配")
        tmp.replace(ARCHIVE)
    print("校验并安装模型…", flush=True)
    install(ARCHIVE, MODELS)
    print("已安装", MODELS)


if __name__ == "__main__":
    setup()
