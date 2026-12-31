import os
import sys
import time

import pytest

if sys.platform != "win32":
    pytest.skip("Windows panel", allow_module_level=True)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from qingyan import updates
from qingyan.center import Center
from qingyan.core import Settings, Target
from qingyan.model import MODELS
from qingyan.packs import Store
from qingyan.panel import Panel
from qingyan.speech import load_wav


class Sample:
    level = 0.0
    overflow = False

    def start(self, device):
        self.started = time.perf_counter()

    def stop(self):
        return load_wav(MODELS / "test_wavs/zh.wav")


def until(app, condition, timeout=12):
    limit = time.monotonic() + timeout
    while not condition() and time.monotonic() < limit:
        app.processEvents()
        time.sleep(0.01)
    assert condition()


def test_manual_update_and_model_choice(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    calls = []

    def check():
        calls.append(True)
        return updates.Feed("1.0.0", "demo", 1234, "0" * 64, "v1.0.0", "0.4.0")

    monkeypatch.setattr(updates, "check", check)
    dialog = Center(None, Store(tmp_path))
    try:
        assert not calls and dialog.combo.currentData() == "builtin"
        assert "极速" in dialog.combo.currentText()
        assert "高精度" in dialog.combo.itemText(dialog.combo.findData("qwen3-asr-06b-int8"))
        assert "云端轻量" in dialog.remote.text()
        assert "TeleSpeechASR" in dialog.remote.text()
        dialog.combo.setCurrentIndex(dialog.combo.findData("qwen3-asr-06b-int8"))
        assert not dialog.use.isEnabled() and not calls
        dialog.combo.setCurrentIndex(0)
        dialog.check.click()
        until(app, lambda: not dialog.busy)
        assert calls == [True] and not dialog.download.isHidden() and not dialog.release.isHidden()
        dialog.use.click()
        assert dialog.choice == "builtin"
    finally:
        dialog.pool.shutdown()
        dialog.close()


def test_mode_opt_in_preserves_existing_provider_and_offline_removes_key(tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton

    from qingyan import cloud

    app = QApplication.instance() or QApplication([])
    store = Store(tmp_path / "models")
    path = tmp_path / "cloud.bin"
    for existing in (None, cloud.Option(cloud.MODELS[0], "test-previous")):
        cloud.save(path, existing)
        dialog = Center(None, store)
        seen = []

        def fill(existing=existing, seen=seen):
            prompt = app.activeModalWidget()
            model = prompt.findChild(QComboBox)
            key = prompt.findChild(QLineEdit)
            seen.append((model.currentText(), key.text(), key.echoMode()))
            if not existing:
                key.setText("test-current")
            for b in prompt.findChildren(QPushButton):
                if "同意" in b.text():
                    b.click()
                    break
            if prompt.isVisible():
                prompt.reject()

        try:
            QTimer.singleShot(0, fill)
            dialog.settings()
            expected = existing or cloud.Option("TeleAI/TeleSpeechASR", "test-current")
            assert seen == [(expected.model, "", QLineEdit.EchoMode.Password)]
            assert cloud.read(path) == expected
        finally:
            dialog.pool.shutdown()
            dialog.close()
        offline = Center(None, store)
        try:
            offline.use.click()
            assert offline.choice == "builtin" and not path.exists()
        finally:
            offline.pool.shutdown()
            offline.close()


def test_cloud_mode_never_warms_local_and_honors_cancel(tmp_path, monkeypatch):
    import numpy as np

    from qingyan import cloud
    from qingyan import panel as ui

    app = QApplication.instance() or QApplication([])
    cfg = tmp_path / "settings.json"
    cloud.save(tmp_path / "cloud.bin", cloud.Option(cloud.MODELS[0], "fake-test-value"))
    calls = []
    monkeypatch.setattr(ui, "Engine", lambda *a: calls.append("local"))
    monkeypatch.setattr(cloud, "transcribe", lambda *a: calls.append("post") or "识别完成")
    recorder = Sample()
    recorder.stop = lambda: (np.ones(16000, dtype=np.float32) * 0.02, 16000)
    panel = Panel(config_path=cfg, recorder=recorder)
    try:
        until(app, lambda: panel.phase == "idle")
        assert not calls and "硅基流动" in panel.info.text()
        panel.command("start", None)
        panel.command("cancel", None)
        until(app, lambda: panel.phase == "idle")
        assert not calls
        panel.begin(None, True)
        until(app, lambda: panel.phase == "recording")
        panel.finish(False)
        until(app, lambda: panel.phase == "idle")
        assert calls == ["post"] and panel.result.toPlainText() == "识别完成"

        def failed(*args):
            raise cloud.Unavailable()

        monkeypatch.setattr(cloud, "transcribe", failed)
        panel.begin(None, True)
        until(app, lambda: panel.phase == "recording")
        panel.finish(False)
        until(app, lambda: panel.phase == "idle")
        assert calls == ["post"] and "硅基流动" in panel.note.text()
        from types import SimpleNamespace

        panel.option = cloud.Option(cloud.MODELS[0], "fake-test-value", True)
        local = SimpleNamespace(decode=lambda *args: calls.append("local") or "本地结果")
        monkeypatch.setattr(ui, "Engine", lambda *args: local)
        panel.begin(None, True)
        until(app, lambda: panel.phase == "recording")
        panel.finish(False)
        until(app, lambda: panel.phase == "idle")
        assert calls == ["post", "local"] and panel.result.toPlainText() == "本地结果"
        assert "本地识别" in panel.note.text()
    finally:
        panel.shutdown()
        panel.hide()


@pytest.mark.model
def test_panel_release_before_open_cancel_pause_and_settings(tmp_path):
    if not (MODELS / "model.int8.onnx").exists():
        pytest.skip("run setup.cmd first")
    app = QApplication.instance() or QApplication([])
    file = tmp_path / "settings.json"
    panel = Panel(config_path=file, recorder=Sample())
    try:
        panel.show()
        until(app, lambda: panel.phase == "idle")
        panel.key.setCurrentIndex(panel.key.findData("right"))
        assert Settings.load(file).key == "right"
        panel.toggle_pause()
        panel.command("start", None)
        assert panel.phase == "idle"
        panel.toggle_pause()
        panel.command("start", None)
        panel.command("cancel", None)
        until(app, lambda: panel.phase == "idle")
        assert not panel.result.toPlainText()
        panel.command("start", None)
        panel.command("finish", None)
        until(app, lambda: panel.phase == "idle")
        assert "早上9点" in panel.result.toPlainText()
        panel.clear_button.click()
        assert not panel.result.toPlainText()
        panel.command("start", Target(int(panel.winId()), int(panel.winId()), 0))
        until(app, lambda: panel.phase == "recording")
        panel.command("finish", None)
        until(app, lambda: panel.phase == "idle", 3)
        assert "早上9点" in panel.result.toPlainText()
    finally:
        panel.shutdown()
        panel.hide()
