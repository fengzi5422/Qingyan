"""Small custom-painted controls shared by the panel and recording overlay."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QWidget,
)

STYLE = """
QWidget { font-family:"Microsoft YaHei UI"; font-size:13px; color:#192f31; }
QWidget#panel {background:#f1f5f4;}
QFrame#card {background:white;border:1px solid #dce5e2;border-radius:16px;}
QFrame#hero {background:#103736;border-radius:18px;}
QLabel {background:transparent;}
QLabel#name {font-size:22px;font-weight:700;letter-spacing:1px;}
QLabel#sub {font-size:12px;color:#617676;}
QLabel#headline {font-size:24px;color:#f6fffc;font-weight:700;}
QLabel#status {font-size:12px;color:#77efc5;font-weight:600;}
QLabel#note {color:#c4dcd6;font-size:12px;}
QLabel#heading {font-size:15px;font-weight:700;}
QPushButton {background:white;border:1px solid #d1deda;border-radius:9px;padding:7px 15px;font-weight:600;}
QPushButton:hover {background:#e0f5ed;color:#006951;border-color:#78cdb0;}
QPushButton:pressed {background:#c1ecdd;}
QPushButton#try {background:#8ff5cc;color:#123735;border:0;padding:9px 19px;}
QPushButton#try:hover {background:#c0ffe1;}
QPushButton#try:pressed {background:#51ddac;}
QPushButton#link {background:transparent;color:#00745c;border:none;padding:4px 5px;}
QPushButton#link:hover {background:#e6f6ef;}
QPushButton:disabled,QPushButton#link:disabled {color:#97a9a6;}
QComboBox {background:#f7faf9;border:1px solid #dce6e2;border-radius:8px;padding:7px 10px;min-height:18px;}
QComboBox:hover,QComboBox:focus {border-color:#30a387;}
QComboBox::drop-down {border:none;width:27px;}
QComboBox::down-arrow {image:none;}
QComboBox QAbstractItemView {background:white;selection-background-color:#def6ec;selection-color:#115d4f;outline:0;}
QPlainTextEdit {background:#f7faf9;border-radius:9px;border:1px solid #edf2ef;padding:6px;font-size:14px;selection-background-color:#137d68;}
QCheckBox {spacing:7px;}
QMenu {background:white;border:1px solid #dce6e2;padding:5px;}
QMenu::item {padding:7px 20px;border-radius:5px;}
QMenu::item:selected {background:#def6ec;}
"""


def mark():
    pic = QPixmap(96, 96)
    pic.fill(Qt.GlobalColor.transparent)
    p = QPainter(pic)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0c6153"))
    p.drawRoundedRect(QRectF(0, 0, 96, 96), 26, 26)
    p.setPen(QPen(QColor("#91f8cd"), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for i, h in enumerate((6, 16, 26, 12, 5)):
        p.drawLine(20 + i * 14, 48 - h, 20 + i * 14, 48 + h)
    p.end()
    return QIcon(pic)


class Choice(QComboBox):
    def paintEvent(self, event):
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        p = QStylePainter(self)
        p.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
        p.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#65857e"), 1.6))
        x, y = self.width() - 18, self.height() / 2
        p.drawLine(QPointF(x - 4, y - 2), QPointF(x, y + 2))
        p.drawLine(QPointF(x, y + 2), QPointF(x + 4, y - 2))
        p.end()

    def wheelEvent(self, event):
        event.ignore()


class Wave(QWidget):
    def __init__(self, width, height):
        super().__init__()
        self.setFixedSize(width, height)
        self.history = [0.0] * 32
        self.active = False

    def sample(self, level):
        self.active = level is not None
        if self.active:
            self.history = self.history[1:] + [level]
        else:
            self.history = [0.0] * 32
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        count = 32 if self.width() > 120 else 14
        gap = self.width() / count
        for i in range(count):
            if self.active:
                amp = 0.05 + 0.88 * math.sqrt(self.history[-count + i])
            else:
                amp = 0.05 + 0.89 * math.exp(-(((i / count - 0.49) * 3.5) ** 2)) * (
                    0.16 + 0.84 * math.sin(i * 0.61) ** 2
                )
            color = QColor("#84f3c4")
            color.setAlphaF(0.42 + amp * 0.57)
            p.setPen(QPen(color, gap * 0.52, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            center = self.height() / 2
            bar = amp * (center - 3)
            x = (i + 0.5) * gap
            p.drawLine(QPointF(x, center - bar), QPointF(x, center + bar))
        p.end()


class Overlay(QWidget):
    def __init__(self):
        f = Qt.WindowType
        super().__init__(
            None,
            f.Tool
            | f.FramelessWindowHint
            | f.WindowStaysOnTopHint
            | f.WindowDoesNotAcceptFocus
            | f.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        box = QHBoxLayout(self)
        box.setContentsMargins(19, 11, 19, 11)
        box.setSpacing(13)
        self.wave = Wave(66, 26)
        self.caption = QLabel()
        self.caption.setStyleSheet('color:white;font:600 13px "Microsoft YaHei UI";')
        box.addWidget(self.wave)
        box.addWidget(self.caption)
        self.timeout = QTimer(self, singleShot=True)
        self.timeout.timeout.connect(self.hide)

    def display(self, text, timeout=0):
        self.timeout.stop()
        self.caption.setText(text)
        self.adjustSize()
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        self.move(area.center().x() - self.width() // 2, area.bottom() - self.height() - 48)
        self.show()
        if timeout:
            self.timeout.start(timeout)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 48, 47, 242))
        p.drawRoundedRect(self.rect(), 23, 23)
        p.end()
