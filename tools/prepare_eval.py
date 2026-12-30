"""Download the pinned data archives for the local Windows evaluation."""

import hashlib
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "qwen": (
        "qwen3-asr-0.6B-int8-2026-03-25",
        "393f8a14e2f5fb96746aaab342997a40641001fbd5bf9592a080a8329178ee96",
    ),
    "nano": (
        "funasr-nano-int8-2025-12-30",
        "eb43d7ccc2e86b243f6a03b7df361033dda66db9523d1a92bf6aca2b50c9476b",
    ),
}


def main(label):
    name, expected = MODELS[label]
    root = ROOT / ".cache" / "bench"
    root.mkdir(exist_ok=True, parents=True)
    archive = root / (label + ".tar.bz2")
    prefix = "sherpa-onnx-" + name
    if not archive.exists():
        part = archive.with_suffix(".part")
        subprocess.run(
            [
                "curl.exe",
                "-fsSL",
                "--retry",
                "4",
                "-C",
                "-",
                "--output",
                str(part),
                "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
                + prefix
                + ".tar.bz2",
            ],
            check=True,
        )
        part.replace(archive)
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError("SHA-256 mismatch")
    with tarfile.open(archive, "r|bz2") as tf:
        for item in tf:
            if not item.isfile() or not item.name.startswith(prefix + "/"):
                continue
            file = (root / label / item.name[len(prefix) + 1 :]).resolve()
            if not file.is_relative_to((root / label).resolve()):
                raise ValueError
            if (
                file.suffix.lower() not in (".onnx", ".txt", ".json", ".model", ".md")
                and file.name != "LICENSE"
            ):
                continue
            file.parent.mkdir(exist_ok=True, parents=True)
            with tf.extractfile(item) as src, file.open("wb") as dest:
                shutil.copyfileobj(src, dest)
            print(file.name, item.size, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
