"""Build and self-test the offline single-file Windows distribution."""

import os
import subprocess
import sys
import sysconfig
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qingyan.model import CED, CED_FILES, MODELS, NAME, TAGGER, setup, setup_tagger


def main():
    os.chdir(ROOT)
    os.environ["PYINSTALLER_CONFIG_DIR"] = str(ROOT / ".cache/pyinstaller")
    if not (MODELS / "model.int8.onnx").exists():
        setup()
    setup_tagger()
    from PySide6.QtWidgets import QApplication

    from qingyan.widgets import mark

    app = QApplication([])
    app.setApplicationName("轻言")
    work = ROOT / "build/windows"
    work.mkdir(parents=True, exist_ok=True)
    icon = work / "qingyan.ico"
    if not mark().pixmap(96, 96).save(str(icon), "ICO"):
        raise RuntimeError("icon export failed")
    name = "Qingyan-0.7.0-windows-x64"
    lib = Path(sysconfig.get_path("purelib"))
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--noupx",
        "--name",
        name,
        "--paths",
        str(ROOT / "src"),
        "--icon",
        str(icon),
        "--specpath",
        str(work),
        "--workpath",
        str(work / "work"),
        "--distpath",
        str(ROOT / "dist"),
        "--log-level",
        "WARN",
        "--hidden-import",
        "qingyan.__main__",
        "--hidden-import",
        "_cffi_backend",
        "--add-binary",
        f"{lib}/sherpa_onnx/lib/onnxruntime.dll;.",
        "--add-binary",
        f"{lib}/_sounddevice_data/portaudio-binaries/libportaudio64bit.dll;_sounddevice_data/portaudio-binaries",
        "--add-data",
        f"{ROOT}/THIRD_PARTY.md;.",
        "--add-data",
        f"{ROOT}/updates/verify.der;updates",
    ]
    for f in ["model.int8.onnx", "tokens.txt", "LICENSE", "README.md", "test_wavs/zh.wav"]:
        args += ["--add-data", f"{MODELS / f};models/{NAME}/{Path(f).parent.as_posix()}"]
    for file in CED_FILES:
        args += ["--add-data", f"{TAGGER / file};models/{CED}"]
    args += ["--add-data", f"{ROOT}/docs/CED-NOTICE.txt;licenses/ced"]
    for dep in (
        "numpy",
        "PySide6-Essentials",
        "shiboken6",
        "sounddevice",
        "cffi",
        "cryptography",
        "sherpa-onnx",
        "sherpa-onnx-core",
    ):
        dist = metadata.distribution(dep)
        for f in dist.files or []:
            if ".dist-info/" in str(f) and f.name.lower().startswith(
                ("license", "copying", "notice")
            ):
                args += ["--add-data", f"{dist.locate_file(f)};licenses/{dep}"]
    subprocess.run([*args, str(ROOT / "tools/windows_entry.py")], check=True)
    exe = ROOT / "dist" / (name + ".exe")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PATH"] = os.pathsep.join(
        [os.environ["SystemRoot"] + "\\System32", os.environ["SystemRoot"]]
    )
    (work / "selfcheck").mkdir(parents=True, exist_ok=True)
    env["LOCALAPPDATA"] = str(work / "selfcheck")
    subprocess.run([str(exe), "--check"], cwd=work, env=env, timeout=120, check=True)
    print("EXE self-check passed", exe, exe.stat().st_size)


if __name__ == "__main__":
    main()
