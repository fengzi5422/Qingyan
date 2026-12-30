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
        dialog.check.click()
        until(app, lambda: not dialog.busy)
        assert calls == [True] and not dialog.download.isHidden() and not dialog.release.isHidden()
        dialog.use.click()
        assert dialog.choice == "builtin"
    finally:
        dialog.pool.shutdown()
        dialog.close()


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
