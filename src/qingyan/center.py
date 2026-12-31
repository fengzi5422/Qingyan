"""Manage local data packs from the control panel."""

import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from . import cloud, updates
from .packs import APP

QWEN = "qwen3-asr-06b-int8"


class Center(QDialog):
    done = Signal(object)
    progress = Signal(int)

    def __init__(self, parent, store):
        super().__init__(parent)
        self.store = store
        self.choice = None
        self.cloud_path = store.root.parent / "cloud.bin"
        self.option = cloud.read(self.cloud_path)
        self.changed = False
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="packs")
        self.done.connect(self.finish_job, Qt.ConnectionType.QueuedConnection)
        self.busy = False
        self.setWindowTitle("轻言 · 模型中心")
        self.setMinimumWidth(432)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(10)
        self.heading = QLabel(
            "当前使用  ·  "
            + (
                "云端轻量 · " + self.option.model.split("/")[-1]
                if self.option
                else self.label(store.active())
            )
        )
        self.heading.setObjectName("heading")
        layout.addWidget(self.heading)
        layout.addWidget(QLabel("本地离线  ·  不上传录音"))
        self.combo = QComboBox()
        layout.addWidget(self.combo)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        self.use = self.button(
            "切回本地并删除密钥" if self.option else "使用所选离线模型", self.choose
        )
        self.combo.currentIndexChanged.connect(self.update_mode)
        self.remote = self.button(
            "云端轻量  ·  "
            + (self.option.model.split("/")[-1] if self.option else "TeleSpeechASR")
            + "  ›",
            self.settings,
        )
        layout.addWidget(QLabel("硅基流动  ·  自备 API Key，启用后上传录音，可能收费"))
        layout.addWidget(QLabel("模型和应用更新"))
        self.open = self.button("导入本地 .qymodel 文件", self.pick)
        self.cancelled = Event()
        self.feed = None
        self.check = self.button(
            f"检查应用和模型更新  ·  v{APP}",
            lambda: self.run("正在向 GitHub 请求签名清单…", updates.check),
        )
        self.release = self.button(
            "下载新版应用", lambda: webbrowser.open(f"{updates.BASE}/tag/v{self.feed.release}")
        )
        self.download = self.button("下载模型", self.download_pack)
        self.cancel = self.button("取消下载", self.cancelled.set)
        self.release.hide()
        self.download.hide()
        self.cancel.hide()
        self.progress.connect(lambda n: self.note.setText(f"下载中  {n}%    中断后可继续下载"))
        self.note = QLabel("本机自动增益、稳态降噪和纯笑声过滤已开启。")
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.note)
        self.refresh(store.active())

    def button(self, title, callback):
        b = QPushButton(title)
        b.setObjectName("pause")
        b.clicked.connect(callback)
        self.layout().addWidget(b)
        return b

    @staticmethod
    def label(name):
        if name == QWEN:
            return "高精度 · Qwen3-ASR 0.6B"
        return "极速 · SenseVoice" if name == "builtin" else name

    def refresh(self, name):
        self.installed = set(self.store.installed())
        self.combo.clear()
        for item in ["builtin", QWEN, *sorted(self.installed - {QWEN})]:
            suffix = "  ·  待下载" if item == QWEN and item not in self.installed else ""
            self.combo.addItem(self.label(item) + suffix, item)
        self.combo.setCurrentIndex(max(0, self.combo.findData(name)))
        self.update_mode()

    def update_mode(self):
        name = self.combo.currentData()
        missing = name == QWEN and QWEN not in self.installed
        self.use.setEnabled(not self.busy and not missing)
        if missing:
            hint = "点下方「检查应用和模型更新」再下载或导入增强包。请预留 2.2 GB 空间。"
        elif name == QWEN:
            hint = "适合方言、地域口音和带笑听写。自动识别语言，占用更多内存。"
        else:
            hint = "适合日常短句。可在主面板指定中文或粤语，减少方言被误判为外语的情况。"
        self.detail.setText(hint)

    def choose(self):
        if not self.use.isEnabled():
            return
        if self.option:
            try:
                cloud.save(self.cloud_path, None)
            except OSError:
                self.note.setText("无法删除密钥，设置未更改。")
                return
            self.changed = True
        self.choice = self.combo.currentData()
        self.accept()

    def settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("云端轻量 · 硅基流动")
        layout = QVBoxLayout(dialog)
        layout.setSpacing(14)
        dialog.setMinimumWidth(390)
        note = QLabel(
            "启用后，松开按键将把本次录音发送给硅基流动，包含面板试说。服务可能收费。密钥由 Windows 当前账户加密保存。切回本地可删除密钥。"
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        models = QComboBox()
        models.addItems(cloud.MODELS)
        models.setCurrentText(cloud.DEFAULT)
        key = QLineEdit()
        key.setEchoMode(QLineEdit.EchoMode.Password)
        key.setPlaceholderText(
            "填写自己的 API Key" if not self.option else "留空沿用已保存的 API Key"
        )
        fallback = QCheckBox("网络或服务失败时在本机重试一次")
        if self.option:
            models.setCurrentText(self.option.model)
            fallback.setChecked(self.option.fallback)
        enable = QPushButton("同意发送录音并启用云端")
        cancel = QPushButton("取消")
        for item in (models, key, fallback, enable, cancel):
            layout.addWidget(item)
        cancel.clicked.connect(dialog.reject)

        def apply():
            value = key.text().strip() or (self.option.key if self.option else "")
            try:
                cloud.save(
                    self.cloud_path, cloud.Option(models.currentText(), value, fallback.isChecked())
                )
            except (OSError, ValueError):
                note.setText(
                    "请检查 API Key 和本机凭据存储。保存成功后，录音将发送至硅基流动，可能收费。"
                )
                return
            self.changed = True
            dialog.accept()

        enable.clicked.connect(apply)
        if dialog.exec():
            self.accept()
        key.clear()
        dialog.deleteLater()

    def download_pack(self):
        self.cancelled.clear()
        self.run(
            "正在连接 GitHub…",
            lambda: updates.download(
                self.store, self.feed, self.progress.emit, self.cancelled.is_set
            ),
        )
        self.cancel.setEnabled(True)
        self.cancel.show()

    def pick(self):
        filename, _ = QFileDialog.getOpenFileName(self, "导入模型包", "", "轻言模型 (*.qymodel)")
        if filename:

            def install():
                with Path(filename).open("rb") as stream:
                    return self.store.install(stream)

            self.run("正在校验签名及文件…", install)

    def run(self, message, work):
        self.busy = True
        self.note.setText(message)
        for b in self.findChildren(QPushButton):
            b.setEnabled(False)

        def job():
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001 - report worker failures without logging paths
                result = exc
            self.done.emit(result)

        self.pool.submit(job)

    def finish_job(self, result):
        self.busy = False
        self.cancel.hide()
        for b in self.findChildren(QPushButton):
            b.setEnabled(True)
        self.update_mode()
        if isinstance(result, updates.Feed):
            self.feed = result
            self.release.setVisible(result.upgrade)
            self.release.setText(f"打开新版 v{result.release} 下载页")
            self.download.setVisible(
                result.compatible and result.name not in self.store.installed()
            )
            self.download.setText(f"下载 {result.name}  ·  {result.size / 1048576:.0f} MiB")
            message = "有应用更新。" if result.upgrade else "应用已是最新。"
            if not result.compatible:
                message += "请先升级应用再下载此模型。"
            elif result.name in self.store.installed():
                message += "推荐模型已安装。"
            elif result.name == "sensevoice-20240717":
                message += "参考包与内置模型相同，无需重复下载。"
            else:
                message += "增强包需约 2.2 GB 存储空间和 2 GB 内存，校验后手动切换。"
            self.note.setText(message)
        elif isinstance(result, InterruptedError):
            self.note.setText("已取消，再次下载时将尝试续传。")
        elif isinstance(result, Exception):
            self.note.setText("操作失败，请检查签名、版本、网络或可用空间。原模型仍可用。")
        else:
            self.refresh(result)
            if self.feed and self.feed.name == result:
                self.download.hide()
            self.note.setText("已校验并安装。确认上方所选的离线模式即可切换。")

    def reject(self):
        if not self.busy:
            super().reject()
