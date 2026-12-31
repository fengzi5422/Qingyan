"""Validate the public file set and export only committed project files."""

import subprocess
from pathlib import PurePosixPath
from zipfile import ZipFile

from .core import ROOT
from .model import CED_FILES, digest
from .updates import parse

SLUG = "Qingyan-0.7.0"


def check_source(paths):
    for entry in paths:
        p = PurePosixPath(entry.lower())
        if set(p.parts) & {
            ".signing",
            ".env",
            ".venv",
            "models",
            "var",
            ".cache",
            ".gradle",
            "build",
            "dist",
            "local.properties",
            "password.txt",
        } or p.suffix in {
            ".jks",
            ".keystore",
            ".pem",
            ".p12",
            ".key",
            ".wav",
            ".onnx",
            ".apk",
            ".exe",
            ".aar",
            ".log",
            ".env",
            ".bin",
        }:
            raise ValueError(f"不应进入源码包的文件 {entry}")
        if p.suffix in {".qymodel", ".part"}:
            raise ValueError("源码不能含模型包或下载缓存")


def check_apk(paths):
    required = {"assets/model.int8.onnx", "assets/tokens.txt", "assets/THIRD_PARTY.md"}
    required.update({"assets/ced/" + f for f in CED_FILES})
    required.add("assets/CED-NOTICE.txt")
    for abi in ("arm64-v8a", "x86_64"):
        required.update(
            f"lib/{abi}/{lib}" for lib in ("libonnxruntime.so", "libsherpa-onnx-jni.so")
        )
    missing = required.difference(paths)
    if missing:
        raise ValueError(f"APK 缺少 {sorted(missing)}")


def export():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    if git("status", "--porcelain"):
        raise RuntimeError("请先核对并提交当前代码，确保导出的版本与 HEAD 一致")
    check_source(git("ls-tree", "-r", "--name-only", "-z", "HEAD").decode("utf8").split("\0"))
    output = ROOT / "dist"
    apk = output / f"{SLUG}-android.apk"
    exe = output / f"{SLUG}-windows-x64.exe"
    source = output / f"{SLUG}-source.zip"
    with ZipFile(apk) as package:
        check_apk(package.namelist())
        if package.read("assets/verify.der") != (ROOT / "updates/verify.der").read_bytes():
            raise ValueError("APK 模型验证身份错误")
        if package.testzip():
            raise ValueError("APK 数据校验失败")
    with exe.open("rb") as f:
        if f.read(2) != b"MZ":
            raise ValueError("EXE 文件头错误")
    git("archive", "--format=zip", f"--prefix={SLUG}/", f"--output={source}", "HEAD")
    with ZipFile(source) as archive:
        check_source(archive.namelist())
        if archive.testzip():
            raise ValueError("源码包校验失败")
    feed = parse((ROOT / "updates/stable.txt").read_bytes())
    model = output / (feed.name + ".qymodel")
    if model.stat().st_size != feed.size or digest(model) != feed.sha:
        raise ValueError("模型包与签名清单不符")
    sums = "".join(f"{digest(path)}  {path.name}\n" for path in (exe, apk, source, model))
    (output / "SHA256SUMS.txt").write_text(sums, encoding="ascii", newline="\n")
    print(sums)


if __name__ == "__main__":
    export()
