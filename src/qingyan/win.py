"""Windows keyboard/mouse capture and foreground-only input dispatch."""

import ctypes as ct
import logging
import threading
from ctypes import wintypes as w
from time import monotonic

from .core import Hold, Settings, Target, may_write

logger = logging.getLogger(__name__)

user = ct.WinDLL("user32", use_last_error=True)
kernel = ct.WinDLL("kernel32", use_last_error=True)
ULONG_PTR = ct.c_size_t
LRESULT = ct.c_ssize_t
HOOKPROC = ct.WINFUNCTYPE(LRESULT, ct.c_int, w.WPARAM, w.LPARAM)


class KEYBDINPUT(ct.Structure):
    _fields_ = [
        ("wVk", w.WORD),
        ("wScan", w.WORD),
        ("dwFlags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ULONG_PTR),
    ]


class MOUSEINPUT(ct.Structure):
    _fields_ = [
        ("dx", w.LONG),
        ("dy", w.LONG),
        ("mouseData", w.DWORD),
        ("dwFlags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ULONG_PTR),
    ]


class Payload(ct.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ct.Structure):
    _anonymous_ = ("payload",)
    _fields_ = [("type", w.DWORD), ("payload", Payload)]


class GUITHREADINFO(ct.Structure):
    _fields_ = [
        ("size", w.DWORD),
        ("flags", w.DWORD),
        ("active", w.HWND),
        ("focus", w.HWND),
        ("capture", w.HWND),
        ("menu", w.HWND),
        ("move", w.HWND),
        ("caret", w.HWND),
        ("rect", w.RECT),
    ]


class KBDHOOK(ct.Structure):
    _fields_ = [
        ("vk", w.DWORD),
        ("scan", w.DWORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ULONG_PTR),
    ]


class MOUSEHOOK(ct.Structure):
    _fields_ = [
        ("point", w.POINT),
        ("data", w.DWORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ULONG_PTR),
    ]


def bind(fn, result, *args):
    fn.argtypes = args
    fn.restype = result
    return fn


send = bind(user.SendInput, w.UINT, w.UINT, ct.POINTER(INPUT), ct.c_int)
query_gui = bind(user.GetGUIThreadInfo, w.BOOL, w.DWORD, ct.POINTER(GUITHREADINFO))
class_name = bind(user.GetClassNameW, ct.c_int, w.HWND, w.LPWSTR, ct.c_int)
style = bind(user.GetWindowLongW, w.LONG, w.HWND, ct.c_int)
key_state = bind(user.GetAsyncKeyState, ct.c_short, ct.c_int)
install_hook = bind(user.SetWindowsHookExW, w.HANDLE, ct.c_int, HOOKPROC, w.HINSTANCE, w.DWORD)
unhook = bind(user.UnhookWindowsHookEx, w.BOOL, w.HANDLE)
next_hook = bind(user.CallNextHookEx, LRESULT, w.HANDLE, ct.c_int, w.WPARAM, w.LPARAM)
module = bind(kernel.GetModuleHandleW, w.HMODULE, w.LPCWSTR)
set_timer = bind(user.SetTimer, ULONG_PTR, w.HWND, ULONG_PTR, w.UINT, ct.c_void_p)
kill_timer = bind(user.KillTimer, w.BOOL, w.HWND, ULONG_PTR)
post = bind(user.PostThreadMessageW, w.BOOL, w.DWORD, w.UINT, w.WPARAM, w.LPARAM)
get_msg = bind(user.GetMessageW, ct.c_int, ct.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)

VK = {**{f"F{i}": 111 + i for i in range(1, 13)}, "space": 32, "escape": 27}
KEY_NAMES = {v: k for k, v in VK.items()}
MOUSE = {"right": (8, 0), "middle": (32, 0), "back": (128, 1), "forward": (128, 2)}
BUTTONS = {0x201: "left", 0x204: "right", 0x205: "right", 0x207: "middle", 0x208: "middle"}


def foreground(epoch):
    info = GUITHREADINFO()
    info.size = ct.sizeof(info)
    if not query_gui(0, ct.byref(info)) or not info.active or not info.focus or info.flags & 0x1E:
        return None
    name = ct.create_unicode_buffer(128)
    class_name(info.focus, name, len(name))
    if name.value.lower().startswith(("edit", "richedit")) and style(info.focus, -16) & 0x20:
        return None  # ES_PASSWORD on standard Win32 edit controls
    return Target(info.active, info.focus, epoch)


def modified():
    return any(key_state(vk) & 0x8000 for vk in (16, 17, 18, 91, 92))


def keyboard(vk, flags=0, scan=0):
    return INPUT(type=1, ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags))


def unicode_events(text):
    words = memoryview(text.encode("utf-16-le")).cast("H")
    return [keyboard(0, flags, word) for word in words for flags in (4, 6)]


def paste_events():
    return [keyboard(17), keyboard(86), keyboard(86, 2), keyboard(17, 2)]


def tap_events(key):
    if key in MOUSE:
        flag, data = MOUSE[key]
        return [INPUT(type=0, mi=MOUSEINPUT(mouseData=data, dwFlags=f)) for f in (flag, flag * 2)]
    return [keyboard(VK[key]), keyboard(VK[key], 2)]


def dispatch(events):
    n = len(events)
    if n and send(n, (INPUT * n)(*events), ct.sizeof(INPUT)) != n:
        raise OSError("Windows 拒绝发送输入事件")


def deliver(text, mode, target, current, copy):
    if not text or mode == "manual":
        return "仅预览，可复制"
    if not may_write(target, current()) or modified():
        return "焦点已变化或不可输入，请复制"
    if mode == "paste":
        if not copy(text):
            return "剪贴板写入失败，请手动复制"
        events = paste_events()
    else:
        events = unicode_events(text)
    if not may_write(target, current()) or modified():
        return "焦点已变化，请复制"
    try:
        dispatch(events)
        return "已发送到输入框"
    except OSError:
        return "系统拒绝写入，请复制"


def replay_tap(key):
    dispatch(tap_events(key))


class Hotkeys(threading.Thread):
    """The hook thread never loads a model, touches a device, or waits on Qt."""

    def __init__(self, emit, replay=replay_tap, current=None):
        super().__init__(daemon=True, name="hotkeys")
        self.emit = emit
        self.replay = replay
        self.current = current or (lambda: foreground(self.epoch))
        self.config = Settings(), False
        self.epoch = 0
        self.hold = Hold()
        self.captured = None
        self.target = None
        self.timer = None
        self.ready = threading.Event()
        self.error = None
        self.tid = None

    def configure(self, settings, enabled):
        self.config = settings, enabled

    def handle(self, key, down, modified=False):
        settings, enabled = self.config
        if self.captured is not None and key == self.captured:
            if not down:
                action = self.hold.release()
                self.captured = None
                if action == "tap" and self.current() == self.target:
                    self.replay(key)
                elif action == "finish":
                    self.emit("finish", None)
            return True
        if not down:
            return False
        if self.captured is not None and key == "escape":
            self.hold.cancel()
            self.emit("cancel", None)
            return True
        if enabled and key == settings.key and not modified and self.captured is None:
            self.captured = key
            self.target = self.current()
            self.hold.press(monotonic() * 1000, settings.delay)
            return True
        if self.captured and not self.hold.active and not self.hold.cancelled:
            # Rolling key presses must not turn ordinary typing into dictation.
            self.hold.cancel()
            if self.current() == self.target:
                self.replay(self.captured)
        self.epoch += 1
        return False

    def tick(self, now):
        if self.hold.tick(now):
            if self.config[1]:
                self.emit("start", self.target)
            else:
                self.hold.cancel()

    def _event(self, key, down):
        suppress = self.handle(key, down, down and key == self.config[0].key and modified())
        if self.captured and not self.timer:
            self.timer = set_timer(None, 0, 16, None)
        elif self.timer and not self.captured:
            kill_timer(None, self.timer)
            self.timer = None
        return suppress

    def _keyboard(self, code, msg, ptr):
        if code >= 0:
            data = KBDHOOK.from_address(ptr)
            if not data.flags & 0x10 and self._event(
                KEY_NAMES.get(data.vk, "other"), msg in (0x100, 0x104)
            ):
                return 1
        return next_hook(None, code, msg, ptr)

    def _mouse(self, code, msg, ptr):
        if code >= 0 and msg in (0x201, 0x204, 0x205, 0x207, 0x208, 0x20B, 0x20C):
            data = MOUSEHOOK.from_address(ptr)
            if not data.flags & 1:
                key = BUTTONS.get(msg, "back" if data.data >> 16 == 1 else "forward")
                if self._event(key, msg in (0x201, 0x204, 0x207, 0x20B)):
                    return 1
        return next_hook(None, code, msg, ptr)

    def _guard(self, callback):
        def handler(code, msg, ptr):
            try:
                return callback(code, msg, ptr)
            except Exception:
                logger.exception("Hook event failed")
                return next_hook(None, code, msg, ptr)

        return HOOKPROC(handler)

    def run(self):
        callbacks = [self._guard(self._keyboard), self._guard(self._mouse)]
        handles = []
        try:
            self.tid = kernel.GetCurrentThreadId()
            for kind, callback in zip((13, 14), callbacks):
                handle = install_hook(kind, callback, module(None), 0)
                if not handle:
                    raise ct.WinError(ct.get_last_error())
                handles.append(handle)
            msg = w.MSG()
            user.PeekMessageW(ct.byref(msg), None, 0, 0, 0)
            self.ready.set()
            while True:
                result = get_msg(ct.byref(msg), None, 0, 0)
                if result == 0:
                    break
                if result < 0:
                    raise ct.WinError(ct.get_last_error())
                if msg.message == 0x113 and self.timer == msg.wParam:
                    self.tick(monotonic() * 1000)
        except Exception as exc:
            self.error = exc
            logger.exception("Hotkey service stopped")
            self.emit("error", None)
        finally:
            if self.timer:
                kill_timer(None, self.timer)
            for handle in handles:
                unhook(handle)
            self.ready.set()

    def close(self):
        self.configure(self.config[0], False)
        if self.is_alive() and self.ready.wait(2) and self.tid:
            post(self.tid, 0x12, 0, 0)
            self.join(2)
