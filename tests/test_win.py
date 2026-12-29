import ctypes as ct
import sys
from time import monotonic

import pytest

if sys.platform != "win32":
    pytest.skip("Windows integration", allow_module_level=True)

from qingyan.core import Settings, Target
from qingyan.win import INPUT, Hotkeys, paste_events, tap_events, unicode_events


def test_unicode_uses_keydown_and_up_for_each_utf16_word():
    assert ct.sizeof(INPUT) == (40 if ct.sizeof(ct.c_void_p) == 8 else 28)
    packet = unicode_events("中😀")
    assert [(x.ki.wScan, x.ki.dwFlags) for x in packet] == [
        (0x4E2D, 4),
        (0x4E2D, 6),
        (0xD83D, 4),
        (0xD83D, 6),
        (0xDE00, 4),
        (0xDE00, 6),
    ]
    assert [(x.ki.wVk, x.ki.dwFlags) for x in paste_events()] == [
        (17, 0),
        (86, 0),
        (86, 2),
        (17, 2),
    ]
    assert [(x.ki.wVk, x.ki.dwFlags) for x in tap_events("space")] == [(32, 0), (32, 2)]
    assert [(x.mi.dwFlags, x.mi.mouseData) for x in tap_events("right")] == [(8, 0), (16, 0)]


@pytest.mark.parametrize("trigger", ["space", "right", "F10", "back"])
def test_tap_vs_hold_and_modified_keys(trigger):
    out = []
    replay = []
    target = Target(52, 12, 9)
    h = Hotkeys(lambda *a: out.append(a), replay.append, lambda: target)
    h.configure(Settings(key=trigger), True)
    assert not h.handle(trigger, True, modified=True)
    assert not h.handle(trigger, False)
    assert h.handle(trigger, True)
    assert h.handle(trigger, False)
    assert replay == [trigger]
    assert h.handle(trigger, True)
    h.tick(monotonic() * 1000 + 700)
    assert h.handle(trigger, True)
    assert h.handle(trigger, False)
    assert out == [("start", target), ("finish", None)]
    assert replay == [trigger]
    h.configure(Settings(key=trigger), False)
    assert not h.handle(trigger, True)


def test_escape_and_interruption():
    out = []
    h = Hotkeys(lambda *a: out.append(a), lambda key: None, lambda: None)
    h.configure(Settings(), True)
    h.handle("F8", True)
    h.tick(monotonic() * 1000 + 700)
    assert h.handle("escape", True)
    assert h.handle("F8", False)
    assert out == [("start", None), ("cancel", None)]
    previous = h.epoch
    assert not h.handle("left", True)
    assert h.epoch != previous


def test_native_hooks_can_start_and_stop_while_disabled():
    h = Hotkeys(lambda *args: None)
    h.start()
    try:
        assert h.ready.wait(3) and not h.error
    finally:
        h.close()
    assert not h.is_alive()


def test_manual_and_lost_focus_do_not_touch_clipboard_or_type():
    from qingyan.win import deliver

    copies = []
    target = Target(11, 12, 1)
    assert "预览" in deliver("测试", "manual", target, lambda: target, copies.append)
    assert "复制" in deliver("测试", "paste", target, lambda: None, copies.append)
    assert not copies


def test_clipboard_busy_never_pastes_previous_contents(monkeypatch):
    from qingyan import win

    target = Target(11, 12, 1)
    packets = []
    monkeypatch.setattr(win, "modified", lambda: False)
    monkeypatch.setattr(win, "dispatch", packets.append)
    message = win.deliver("本次转写", "paste", target, lambda: target, lambda value: False)
    assert not packets
    assert "剪贴板" in message
    win.deliver("本次转写", "paste", target, lambda: target, lambda value: True)
    assert len(packets) == 1
