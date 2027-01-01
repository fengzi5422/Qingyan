"""Build a signed Android release locally. Never put signing material in the source tree tracked by Git."""

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qingyan.model import MODELS, digest, setup, setup_tagger

ANDROID = ROOT / "android"
CACHE = ROOT / ".cache/android"
AAR = "sherpa-onnx-2.0.4.aar"
SHA = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
DEST = ROOT / "dist/Qingyan-0.7.1-android.apk"


def checked(*args, **kwargs):
    subprocess.run(list(map(str, args)), check=True, cwd=ROOT, **kwargs)


def prepare():
    setup_tagger()
    CACHE.mkdir(parents=True, exist_ok=True)
    lib = CACHE / AAR
    if not lib.is_file() or digest(lib) != SHA:
        tmp = lib.with_suffix(".part")
        checked(
            "curl.exe",
            "--fail",
            "--location",
            "--retry",
            "3",
            "--output",
            tmp,
            f"https://github.com/k2-fsa/sherpa-onnx/releases/download/v2.0.4/{AAR}",
        )
        if digest(tmp) != SHA:
            raise ValueError("Unexpected Android runtime checksum")
        tmp.replace(lib)
    for file, sha in (
        ("model.int8.onnx", "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51"),
        ("tokens.txt", "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc"),
    ):
        if not (MODELS / file).is_file() or digest(MODELS / file) != sha:
            setup()
            break


def tests():
    CACHE.mkdir(parents=True, exist_ok=True)
    checked(
        "javac",
        "-encoding",
        "UTF-8",
        "-d",
        CACHE,
        ANDROID / "app/src/main/java/app/qingyan/voice/Session.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/AudioFront.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/CloudAudio.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/BallPolicy.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/BallGesture.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/VoiceQueue.java",
        ANDROID / "tests/PolicyTest.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/Pinyin.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/Composition.java",
        ANDROID / "tests/TypingTest.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/PackStore.java",
        ANDROID / "app/src/main/java/app/qingyan/voice/Updates.java",
        ANDROID / "tests/PackTest.java",
    )
    checked("java", "-ea", "-cp", CACHE, "app.qingyan.voice.PolicyTest")
    checked("java", "-ea", "-cp", CACHE, "app.qingyan.voice.PackTest")
    checked("java", "-ea", "-cp", CACHE, "app.qingyan.voice.TypingTest")


def sign(unsigned, sdk):
    tools = sdk / "build-tools/36.0.0"
    folder = ROOT / ".signing"
    folder.mkdir(exist_ok=True)
    keystore = folder / "qingyan.p12"
    password = folder / "password.txt"
    if keystore.exists() != password.exists():
        raise RuntimeError("Incomplete signing files. Restore your backup first.")
    env = os.environ.copy()
    if not keystore.exists():
        env["QINGYAN_PASS"] = secrets.token_hex(32)
        checked(
            "keytool",
            "-genkeypair",
            "-keystore",
            keystore,
            "-storetype",
            "PKCS12",
            "-alias",
            "qingyan",
            "-dname",
            "CN=Qingyan Android Release",
            "-keyalg",
            "RSA",
            "-keysize",
            "3072",
            "-validity",
            "10950",
            "-storepass:env",
            "QINGYAN_PASS",
            env=env,
        )
        password.write_text(env["QINGYAN_PASS"], encoding="ascii")
    else:
        env["QINGYAN_PASS"] = password.read_text(encoding="ascii").strip()
    DEST.parent.mkdir(exist_ok=True)
    apk = CACHE / "verified.apk"
    checked(
        tools / "apksigner.bat",
        "sign",
        "--ks",
        keystore,
        "--ks-key-alias",
        "qingyan",
        "--ks-pass",
        "env:QINGYAN_PASS",
        "--v4-signing-enabled",
        "false",
        "--out",
        apk,
        unsigned,
        env=env,
    )
    checked(tools / "apksigner.bat", "verify", "--verbose", "--print-certs", apk)
    checked(tools / "zipalign.exe", "-c", "-P", "16", "4", apk)
    apk.replace(DEST)
    print("Signed and verified", DEST, digest(DEST))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--test-only", action="store_true")
    args = parser.parse_args()
    tests()
    if args.test_only:
        return
    sdk = Path(os.environ.get("ANDROID_HOME") or os.environ["ANDROID_SDK_ROOT"])
    os.environ["ANDROID_HOME"] = str(sdk)
    os.environ.setdefault("ANDROID_USER_HOME", str(ROOT / ".cache/android-user"))
    prepare()
    checked(
        ANDROID / "gradlew.bat",
        "-p",
        ANDROID,
        *(["--offline"] if args.offline else []),
        f"-Pandroid.aapt2FromMavenOverride={sdk / 'build-tools/36.0.0/aapt2.exe'}",
        ":app:assembleRelease",
    )
    sign(ANDROID / "app/build/outputs/apk/release/app-release-unsigned.apk", sdk)


if __name__ == "__main__":
    main()
