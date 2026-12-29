import os
import sys

import pytest

if sys.platform != "win32":
    pytest.skip("Windows app", allow_module_level=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from qingyan.__main__ import claim_instance


def test_second_launch_signals_first_instead_of_adding_hooks():
    app = QApplication.instance() or QApplication([])
    endpoint = f"QingyanTests_{os.getpid()}"
    signals = []
    server = claim_instance(endpoint, lambda: signals.append(1))
    try:
        assert claim_instance(endpoint, lambda: None) is None
        for _ in range(10):
            app.processEvents()
        assert signals == [1]
    finally:
        server.close()


def test_frozen_resources_and_user_settings_have_separate_roots(monkeypatch, tmp_path):
    from qingyan import core

    bundle = tmp_path / "unpacked"
    user = tmp_path / "用户数据"
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(user))
    assert core.app_paths() == (bundle, user / "Qingyan")


def test_source_paths_keep_existing_preferences():
    from qingyan import core

    assert core.app_paths() == (core.ROOT, core.ROOT / "var")
