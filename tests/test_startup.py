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
