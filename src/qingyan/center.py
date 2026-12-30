"""Manage local data packs from the control panel."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QDialog, QFileDialog, QLabel, QPushButton, QVBoxLayout


class Center(QDialog):
    done = Signal(object)

    def __init__(self, parent, store):
        super().__init__(parent)
        self.store = store
        self.choice = None
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="packs")
        self.done.connect(self.finish_job, Qt.ConnectionType.QueuedConnection)
        self.busy = False
        self.setWindowTitle("轻言 · 模型中心")
        self.setMinimumWidth(432)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        self.heading = QLabel("当前使用  ·  " + self.label(store.active()))
        self.heading.setObjectName("heading")
        layout.addWidget(self.heading)
        self.combo = QComboBox()
        layout.addWidget(self.combo)
        self.use = self.button("使用所选模型", self.choose)
        self.open = self.button("导入本地 .qymodel 文件", self.pick)
        self.note = QLabel(
            "仅接受轻言签名的 SenseVoice 模型包。切换前自动运行样本自检，内置模型始终可用。"
        )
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
        return "内置 SenseVoice" if name == "builtin" else name

    def refresh(self, name):
        self.combo.clear()
        for item in ["builtin", *self.store.installed()]:
            self.combo.addItem(self.label(item), item)
        self.combo.setCurrentIndex(max(0, self.combo.findData(name)))

    def choose(self):
        self.choice = self.combo.currentData()
        self.accept()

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
        for b in self.findChildren(QPushButton):
            b.setEnabled(True)
        if isinstance(result, Exception):
            self.note.setText("操作失败，请检查签名、版本、网络或可用空间。原模型仍可用。")
        else:
            self.refresh(result)
            self.note.setText("已校验并安装。点击「使用所选模型」完成切换。")

    def reject(self):
        if not self.busy:
            super().reject()
