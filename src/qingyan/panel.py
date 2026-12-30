"""Tray, control panel and the single-flight recording state machine."""

import logging
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import cloud
from .center import Center
from .core import CONFIG, KEYS, LANGS, MODES, Settings
from .model import MODELS
from .packs import Store
from .speech import LIMIT, Engine, Recorder, load_wav, microphones
from .widgets import STYLE, Choice, Overlay, Wave, mark
from .win import Hotkeys, deliver

log = logging.getLogger(__name__)


def copy_text(text):
    clipboard = QApplication.clipboard()
    clipboard.setText(text)
    return clipboard.text() == text


def label(text, style="sub"):
    item = QLabel(text)
    item.setObjectName(style)
    item.setTextFormat(Qt.TextFormat.PlainText)
    return item


def button(text, style="link"):
    item = QPushButton(text)
    item.setObjectName(style)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    return item


def choice(values, selected):
    item = Choice()
    item.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    item.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    for key, text in values.items():
        item.addItem(text, key)
    item.setCurrentIndex(max(0, item.findData(selected)))
    return item


class Panel(QWidget):
    key_event = Signal(str, object)
    completed = Signal(str, object)

    def __init__(self, config_path=CONFIG, recorder=None):
        super().__init__()
        self.config_path = config_path
        self.store = Store(config_path.parent / "models")
        self.settings = Settings.load(config_path)
        self.recorder = recorder or Recorder()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speech")
        self.completed.connect(self._completed, Qt.ConnectionType.QueuedConnection)
        self.hooks = Hotkeys(self.key_event.emit)
        self.key_event.connect(self.command, Qt.ConnectionType.QueuedConnection)
        self.phase = "loading"
        self.engine = None
        self.option = cloud.read(config_path.parent / "cloud.bin")
        self.exiting = self.paused = self.preview = False
        self.overlay = Overlay()
        self.clock = QTimer(self, interval=50)
        self.clock.timeout.connect(self._meter)
        self._build()
        self._tray()
        self.load_engine()

    def _build(self):
        cfg = self.settings
        self.setWindowTitle("轻言 · 语音输入")
        self.setWindowIcon(mark())
        self.setStyleSheet(STYLE)
        self.setMinimumSize(480, 420)
        frame = QVBoxLayout(self)
        frame.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        frame.addWidget(scroll)
        body = QWidget()
        body.setObjectName("panel")
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 17, 22, 13)
        layout.setSpacing(12)
        header = QHBoxLayout()
        symbol = QLabel()
        symbol.setPixmap(self.windowIcon().pixmap(36, 36))
        header.addWidget(symbol)
        header.addSpacing(3)
        header.addWidget(label("轻言", "name"))
        header.addWidget(label("本地语音输入"))
        header.addStretch()
        self.pause_button = button("暂停快捷键", "pause")
        self.pause_button.clicked.connect(self.toggle_pause)
        header.addWidget(self.pause_button)
        layout.addLayout(header)

        banner = QFrame()
        banner.setObjectName("hero")
        hero = QGridLayout(banner)
        hero.setContentsMargins(21, 16, 21, 16)
        hero.setVerticalSpacing(6)
        self.status = label("", "status")
        self.headline = label("", "headline")
        self.note = label("", "note")
        self.wave = Wave(158, 61)
        self.try_button = button("按住试说", "try")
        self.try_button.setToolTip("仅在下方预览，不向其他程序发送文字")
        self.try_button.pressed.connect(lambda: self.begin(None, True))
        self.try_button.released.connect(lambda: self.finish(False) if self.preview else None)
        hero.addWidget(self.status, 0, 0)
        hero.addWidget(self.headline, 1, 0)
        hero.addWidget(self.note, 2, 0)
        hero.addWidget(self.wave, 0, 1, 2, 1, Qt.AlignmentFlag.AlignCenter)
        hero.addWidget(self.try_button, 2, 1, Qt.AlignmentFlag.AlignCenter)
        hero.setColumnStretch(0, 1)
        layout.addWidget(banner)

        self.form = QFrame()
        self.form.setObjectName("card")
        grid = QGridLayout(self.form)
        grid.setContentsMargins(18, 14, 18, 16)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.key = choice(KEYS, cfg.key)
        self.delay = choice({i: f"{i} 毫秒" for i in (160, 260, 380, 500)}, cfg.delay)
        self.language = choice(LANGS, cfg.language)
        self.mode = choice(MODES, cfg.mode)
        for i, (title, field) in enumerate(
            [
                ("触发按键", self.key),
                ("长按时长", self.delay),
                ("识别语言", self.language),
                ("输入方式", self.mode),
            ]
        ):
            field.setAccessibleName(title)
            grid.addWidget(label(title), 2 * (i // 2), i % 2)
            grid.addWidget(field, 2 * (i // 2) + 1, i % 2)
        grid.addWidget(label("麦克风"), 4, 0)
        self.hud = QCheckBox("显示录音浮窗")
        self.hud.setChecked(cfg.hud)
        grid.addWidget(self.hud, 4, 1, Qt.AlignmentFlag.AlignRight)
        try:
            devices = microphones()
        except Exception:
            log.exception("Cannot enumerate devices")
            devices = {}
        choices = {"": "系统默认麦克风", **{k: k for k in devices}}
        if cfg.device and cfg.device not in choices:
            choices[cfg.device] = "已断开 · " + cfg.device
        self.device = choice(choices, cfg.device)
        self.device.setAccessibleName("麦克风")
        grid.addWidget(self.device, 5, 0, 1, 2)
        layout.addWidget(self.form)
        for item in (self.key, self.delay, self.language, self.mode, self.device):
            item.currentIndexChanged.connect(self.configure)
        self.hud.toggled.connect(self.configure)

        recent = QFrame()
        recent.setObjectName("card")
        group = QVBoxLayout(recent)
        group.setContentsMargins(17, 10, 17, 13)
        tools = QHBoxLayout()
        self.meta = label("仅保留在内存中")
        self.copy_button = button("复制")
        self.clear_button = button("清空")
        tools.addWidget(label("最近一次", "heading"))
        tools.addWidget(self.meta)
        tools.addStretch()
        tools.addWidget(self.clear_button)
        tools.addWidget(self.copy_button)
        group.addLayout(tools)
        self.result = QPlainTextEdit()
        self.result.setAccessibleName("识别结果，可校对")
        self.result.setPlaceholderText("在上方试说一句，松开后可以在这里校对文字。")
        self.result.setMinimumHeight(66)
        self.result.setTabChangesFocus(True)
        self.result.setUndoRedoEnabled(False)
        self.result.textChanged.connect(self._buttons)
        self.clear_button.clicked.connect(self.result.clear)
        self.copy_button.clicked.connect(self._copy)
        self._buttons()
        group.addWidget(self.result)
        layout.addWidget(recent, 1)
        footer = QHBoxLayout()
        self.info = label("SenseVoice  ·  CPU 离线识别  ·  不保存录音")
        self.info.setToolTip("SenseVoiceSmall · 阿里巴巴 FunAudioLLM / FunASR · sherpa-onnx INT8")
        footer.addWidget(self.info)
        footer.addStretch()
        self.center_button = button("模型中心")
        self.center_button.clicked.connect(self.models)
        footer.addWidget(self.center_button)
        self.exit_button = button("退出轻言")
        self.exit_button.clicked.connect(QApplication.quit)
        footer.addWidget(self.exit_button)
        layout.addLayout(footer)
        self.resize(566, min(670, self.screen().availableGeometry().height() - 60))

    def _tray(self):
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        self.menu.addAction("打开轻言", self.reveal)
        self.tray_pause = self.menu.addAction("暂停快捷键", self.toggle_pause)
        self.menu.addSeparator()
        self.menu.addAction("退出轻言", QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activate)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _activate(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.reveal()

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _buttons(self):
        has_text = not self.result.document().isEmpty()
        self.copy_button.setEnabled(has_text)
        self.clear_button.setEnabled(has_text)
        if not has_text:
            self.meta.setText("仅保留在内存中")

    def _copy(self):
        ok = copy_text(self.result.toPlainText())
        self.meta.setText("已复制到剪贴板" if ok else "复制失败，请重试")

    def configure(self):
        prev = self.settings
        self.settings = Settings(
            key=self.key.currentData(),
            delay=self.delay.currentData(),
            language=self.language.currentData(),
            mode=self.mode.currentData(),
            device=self.device.currentData(),
            hud=self.hud.isChecked(),
        )
        try:
            self.settings.save(self.config_path)
        except OSError:
            log.exception("Cannot save preferences")
            self.info.setText("设置保存失败，本次运行仍然有效")
        if not self.settings.hud:
            self.overlay.hide()
        if self.settings.language != prev.language:
            self.load_engine()
        elif self.phase == "idle":
            self.idle()

    def _submit(self, kind, fn, *args):
        def job():
            try:
                data = fn(*args)
            except Exception as exc:  # noqa: BLE001 - error boundary for native workers
                log.error("%s failed (%s)", kind, type(exc).__name__)
                data = exc
            self.completed.emit(kind, data)

        self.pool.submit(job)

    def _state(self, phase, status, title, note):
        self.phase = phase
        self.status.setText("●   " + status)
        self.headline.setText(title)
        self.note.setText(note)
        self.tray.setToolTip(("轻言 · 云端 · " if self.option else "轻言 · ") + title)
        idle = phase == "idle"
        self.form.setEnabled(idle or phase == "failed")
        self.language.setEnabled(not self.option and not getattr(self.engine, "enhanced", False))
        self.center_button.setEnabled(idle or phase == "failed")
        self.try_button.setEnabled(idle or (self.preview and phase in ("recording", "opening")))
        self.hooks.configure(self.settings, idle and not self.paused and not self.exiting)

    def load_engine(self):
        if self.option:
            self.engine = None
            self.info.setText("硅基流动  ·  " + self.option.model.split("/")[-1] + "  ·  云端")
            self.info.setToolTip("松开后录音发送至硅基流动")
            self.idle()
            return
        self._state("loading", "准备中", "正在加载模型", "在本机初始化语音识别")
        self._submit("model", self.store.load, lambda path: Engine(self.settings.language, path))

    def models(self):
        if self.phase not in ("idle", "failed"):
            return
        previous = self.phase
        self._state("managing", "模型中心", "正在管理模型", "关闭模型中心后恢复快捷键")
        dialog = Center(self, self.store)
        dialog.exec()
        dialog.pool.shutdown(wait=True)
        name = dialog.choice
        changed = dialog.changed
        if changed:
            self.option = cloud.read(dialog.cloud_path)
        dialog.deleteLater()
        if name is not None and name != self.store.active():

            def probe(path):
                engine = Engine(self.settings.language, path)
                if not engine.decode(*load_wav(MODELS / "test_wavs/zh.wav")):
                    raise ValueError("样本自检失败")
                return engine

            self._state("loading", "自检", "正在试用所选模型", "使用内置音频，不会打开麦克风")
            self._submit("switch", self.store.activate, name, probe)
        elif previous == "failed" or changed:
            self.load_engine()
        else:
            self.idle()

    def idle(self, message=""):
        self.preview = False
        key = KEYS[self.settings.key]
        if self.hooks.error:
            self._state("idle", "快捷键不可用", "请重启轻言", "仍可使用右侧按钮试说")
        elif self.paused:
            self._state("idle", "已暂停", "快捷键已暂停", "仍可使用右侧按钮试说")
        else:
            note = (
                "先定位光标，松开后自动输入"
                if self.settings.mode != "manual"
                else "松开后在下方查看并复制文字"
            )
            self._state("idle", "云端就绪" if self.option else "就绪", f"按住 {key} 说话", note)
        if message:
            self.note.setText(message)
            self._notify(message, 2200)

    def _notify(self, text, timeout=0):
        if self.settings.hud:
            self.overlay.display(("云端 · " if self.option else "") + text, timeout)

    def toggle_pause(self):
        if self.phase == "failed":
            self.pause_button.setText("暂停快捷键")
            self.load_engine()
            return
        self.paused = not self.paused
        text = "恢复快捷键" if self.paused else "暂停快捷键"
        self.pause_button.setText(text)
        self.tray_pause.setText(text)
        if self.phase == "idle":
            self.idle()
        elif self.paused:
            self.finish(True)

    def command(self, action, target):
        if self.exiting:
            return
        if action == "error":
            self.finish(True)
            if self.phase == "idle":
                self.idle()
        elif action == "start" and not self.paused:
            self.begin(target, False)
        elif not self.preview and action in ("finish", "cancel"):
            self.finish(action == "cancel")

    def begin(self, target, preview):
        if self.phase != "idle":
            return
        self.preview = preview
        self.local_only = preview or (target is not None and target.window == int(self.winId()))
        self.target = target
        self.pending = None
        self._state("opening", "准备录音", "正在打开麦克风", "看到「正在聆听」后开始说话")
        self._notify("准备录音…")
        self._submit("open", self.recorder.start, self.settings.device)

    def _meter(self):
        elapsed = perf_counter() - self.recorder.started
        if elapsed >= LIMIT:
            self.finish(bool(self.option))
            return
        self.wave.sample(self.recorder.level)
        self.overlay.wave.sample(self.recorder.level)
        self.status.setText(
            ("●   云端录音   " if self.option else "●   录音中   ")
            + f"{int(elapsed) // 60:02d}:{int(elapsed) % 60:02d} / 01:30"
        )

    def finish(self, cancel):
        if self.phase == "opening":
            self.pending = cancel or bool(self.pending)
        elif self.phase == "recording":
            self.clock.stop()
            self.wave.sample(None)
            self.overlay.wave.sample(None)
            self.cancelled = cancel
            self._state(
                "decoding",
                "云端处理" if self.option else "本地处理",
                "正在取消" if cancel else "正在识别",
                "松开后请保持输入框焦点",
            )
            self._notify("正在取消" if cancel else "正在识别…")
            self._submit("decode", self._decode, cancel)
        elif self.phase == "decoding" and cancel:
            self.cancelled = True

    def _decode(self, cancel):
        samples, rate = self.recorder.stop()
        if cancel or self.cancelled or self.exiting:
            return "", 0
        start = perf_counter()
        self.fell_back = False
        if self.option:

            def valid():
                return (
                    not self.cancelled
                    and not self.exiting
                    and (
                        self.local_only
                        or self.target is None
                        or self.hooks.current() == self.target
                    )
                )

            if not valid():
                return "", 0
            try:
                text = cloud.transcribe(self.option, samples, rate, valid)
            except cloud.Unavailable:
                if not self.option.fallback or not valid():
                    raise
                self.fell_back = True
                engine = self.store.load(lambda path: Engine(self.settings.language, path))
                text = engine.decode(samples, rate) if valid() else ""
        else:
            text = self.engine.decode(samples, rate)
        return text, perf_counter() - start

    def _completed(self, kind, data):
        if self.exiting:
            return
        if isinstance(data, Exception):
            if isinstance(data, cloud.Unavailable):
                self.idle("硅基流动不可用，请检查网络、密钥或余额")
            elif kind == "switch" and self.engine is not None:
                self.idle("模型切换失败，已保留原模型")
            elif kind in ("model", "switch"):
                self._state("failed", "加载失败", "离线模型不可用", "请重新下载完整应用或修复模型")
                self.pause_button.setText("重试加载")
            else:
                self.idle("请检查麦克风和录音权限" if kind == "open" else "识别失败，请重试")
            return
        if kind in ("model", "switch"):
            self.engine = data
            self.info.setText(Center.label(self.store.active()) + "  ·  CPU 离线识别")
            self.info.setToolTip("语音只在本机识别")
            self.pause_button.setText("恢复快捷键" if self.paused else "暂停快捷键")
            self.idle()
        elif kind == "open":
            self._state(
                "recording",
                "正在录音",
                "正在聆听",
                "松开结束" if self.preview else "松开结束  ·  Esc 取消",
            )
            self._notify("正在聆听  ·  松开结束")
            self.clock.start()
            if self.pending is not None:
                self.finish(self.pending)
        else:
            text, seconds = data
            log.info("Recognition finished in %.3f s", seconds)
            if self.cancelled:
                self.idle("已取消")
            elif not text:
                self.idle("未听清，请靠近麦克风再试")
            else:
                self.result.setPlainText(text)
                mode = "manual" if self.local_only or self.recorder.overflow else self.settings.mode
                message = deliver(text, mode, self.target, self.hooks.current, copy_text)
                if self.recorder.overflow:
                    message = "录音有丢帧，请校对后复制"
                self.meta.setText(f"{seconds:.2f} 秒  ·  {len(text)} 字符")
                self.idle(("云端失败，已本地识别 · " if self.fell_back else "") + message)

    def closeEvent(self, event):
        if self.tray.isVisible() and not self.exiting:
            event.ignore()
            self.hide()
        else:
            event.accept()
            QApplication.quit()

    def shutdown(self):
        if self.exiting:
            return
        self.exiting = True
        self.clock.stop()
        self.overlay.hide()
        self.tray.hide()
        self.hooks.close()
        self.pool.submit(self.recorder.stop)
        self.pool.shutdown(wait=True)
