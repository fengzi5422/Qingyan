"""Explicit Windows smoke test. Only send text to our own transient input box."""

import os
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "windows"
from PySide6.QtWidgets import QApplication, QLineEdit

from qingyan.panel import Panel
from qingyan.win import foreground
from test_panel import Sample, until


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    with tempfile.TemporaryDirectory() as work:
        panel = Panel(config_path=Path(work) / "settings.json", recorder=Sample())
        panel.tray.hide()
        edit = QLineEdit()
        edit.setWindowTitle("轻言 · 自动回填测试")
        edit.setPlaceholderText("点击此处，自动验证样本回填")
        edit.resize(360, 48)
        try:
            until(app, lambda: panel.phase == "idle")
            edit.show()
            edit.raise_()
            edit.activateWindow()
            edit.setFocus()
            hwnd = int(edit.winId())

            def local_target():
                current = foreground(0)
                if current and current.window == hwnd and current.focus == hwnd and edit.hasFocus():
                    return current
                return None

            panel.hooks.current = local_target
            until(app, lambda: local_target() is not None, 80)
            # Drive the hold state machine with a simulated press, never send a system hotkey.
            panel.hooks.handle("F8", True)
            panel.hooks.tick(time.monotonic() * 1000 + 500)
            until(app, lambda: panel.phase == "recording")
            assert local_target() is not None
            panel.hooks.handle("F8", False)
            until(app, lambda: panel.phase == "idle")
            assert "早上9点" in panel.result.toPlainText()
            until(app, lambda: edit.text() == panel.result.toPlainText())
            print("PASS: sample -> model -> focus check -> Windows SendInput -> Qt text field")
        finally:
            panel.shutdown()
            edit.close()


if __name__ == "__main__":
    main()
