import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


def app_paths():
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS), Path(os.environ["LOCALAPPDATA"]) / "Qingyan"
    root = Path(__file__).resolve().parents[2]
    return root, root / "var"


ROOT, VAR = app_paths()
CONFIG = VAR / "settings.json"
KEYS = {
    "F8": "F8",
    "right": "鼠标右键",
    "space": "空格",
    "middle": "鼠标中键",
    "back": "鼠标侧键 1",
    "forward": "鼠标侧键 2",
    **{f"F{i}": f"F{i}" for i in range(1, 13)},
}
LANGS = {
    "auto": "自动识别",
    "zh": "中文（普通话 / 方言）",
    "yue": "粤语",
    "en": "英语",
    "ja": "日语",
    "ko": "韩语",
}
MODES = {"type": "直接输入", "paste": "粘贴（覆盖剪贴板）", "manual": "仅预览，手动复制"}


@dataclass(frozen=True)
class Settings:
    key: str = "F8"
    delay: int = 260
    language: str = "auto"
    device: str = ""
    hud: bool = True
    mode: str = "type"

    @classmethod
    def load(cls, file=CONFIG):
        try:
            data = cls(**json.loads(file.read_text(encoding="utf-8")))
            if (
                data.key in KEYS
                and data.language in LANGS
                and data.mode in MODES
                and data.delay in (160, 260, 380, 500)
                and type(data.delay) is int
                and isinstance(data.device, str)
                and type(data.hud) is bool
            ):
                return data
        except (OSError, ValueError, TypeError):
            pass
        return cls()

    def save(self, file=CONFIG):
        file.parent.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(file)


@dataclass(frozen=True)
class Target:
    window: int
    focus: int
    epoch: int


def may_write(original, current):
    return original is not None and original == current


def clean_text(text):
    text = re.sub(r"<\|[^|]*\|>", "", text)
    return " ".join(re.sub(r"[\x00-\x1f]", " ", text).split())


class Hold:
    """A single physical press, including suppressed OS key repeat."""

    deadline = None
    active = False
    cancelled = False

    def press(self, now, delay):
        if self.deadline is not None:
            return False
        self.deadline = now + delay
        self.active = self.cancelled = False
        return True

    def tick(self, now):
        if (
            self.deadline is not None
            and now >= self.deadline
            and not (self.active or self.cancelled)
        ):
            self.active = True
            return True
        return False

    def cancel(self):
        self.cancelled = True

    def release(self):
        if self.deadline is None:
            return None
        self.deadline = None
        if self.cancelled:
            return "drop"
        return "finish" if self.active else "tap"
