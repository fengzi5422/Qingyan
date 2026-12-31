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
CED = "sherpa-onnx-ced-tiny-audio-tagging-2024-04-19"
TAGGER = MODELS.parent / CED
CED_URL = (
    f"https://github.com/k2-fsa/sherpa-onnx/releases/download/audio-tagging-models/{CED}.tar.bz2"
)
CED_SHA = "84baf315b57d61aa69480c4fee878dab54cbc7be3e877db334e65d8b087e23c3"
CED_FILES = {
    "model.int8.onnx": "73aa22e783115f6a4ae169b36089907e07d0fd44795595eddea9c1bfc74cc945",
    "class_labels_indices.csv": "cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429",
}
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


def install(archive, destination, *, sha=SHA, folder=NAME, files=FILES):
    if digest(archive) != sha:
        raise ValueError("模型压缩包 SHA256 不匹配，请重新下载")
    remaining = set(files)
    with tarfile.open(archive, "r|bz2") as package:
        for entry in package:
            if not entry.isfile() or not entry.name.startswith(folder + "/"):
                continue
            name = entry.name[len(folder) + 1 :]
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


def tagged_assets():
    return all(
        (TAGGER / name).is_file() and digest(TAGGER / name) == sha
        for name, sha in CED_FILES.items()
    )


def setup_tagger():
    if tagged_assets():
        return
    TAGGER.parent.mkdir(parents=True, exist_ok=True)
    archive = TAGGER.parent / "ced.tar.bz2"
    if not archive.exists() or digest(archive) != CED_SHA:
        print("下载本地声音分类模型…", flush=True)
        tmp = archive.with_suffix(".part")
        with urllib.request.urlopen(CED_URL, timeout=90) as remote, tmp.open("wb") as local:
            shutil.copyfileobj(remote, local, length=1024 * 1024)
        if digest(tmp) != CED_SHA:
            raise ValueError("分类模型校验失败")
        tmp.replace(archive)
    install(archive, TAGGER, sha=CED_SHA, folder=CED, files=CED_FILES)
    if not tagged_assets():
        raise ValueError("分类模型文件损坏")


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
    setup_tagger()
    print("已安装", MODELS)


if __name__ == "__main__":
    setup()
