import pytest

from qingyan.release import check_apk, check_source


@pytest.mark.parametrize(
    "name",
    [
        ".signing/password.txt",
        "android/local.properties",
        "secret.p12",
        "cloud.bin",
        "models/tokens.txt",
        "var/settings.json",
        "scratch/device.wav",
        "data.qymodel",
        "cache.part",
        ".env",
        ".venv/Scripts/python.exe",
    ],
)
def test_source_export_rejects_local_material(name):
    with pytest.raises(ValueError):
        check_source(["README.md", "android/gradlew", name])


def test_git_source_can_contain_wrapper():
    check_source(["README.md", "android/gradle/wrapper/gradle-wrapper.jar", "src/qingyan/core.py"])


def test_android_package_requires_model_and_both_abis():
    base = [
        "assets/ced/model.int8.onnx",
        "assets/ced/class_labels_indices.csv",
        "assets/CED-NOTICE.txt",
        "assets/model.int8.onnx",
        "assets/tokens.txt",
        "assets/THIRD_PARTY.md",
        "lib/arm64-v8a/libonnxruntime.so",
        "lib/arm64-v8a/libsherpa-onnx-jni.so",
        "lib/x86_64/libonnxruntime.so",
        "lib/x86_64/libsherpa-onnx-jni.so",
    ]
    check_apk(base)
    for item in base:
        with pytest.raises(ValueError):
            check_apk([n for n in base if n != item])
