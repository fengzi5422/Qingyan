"""Application entry point. A second launch restores the existing tray window."""

import logging
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from .core import VAR
from .model import MODELS, tagged_assets
from .panel import Panel
from .speech import load_wav

log = logging.getLogger("qingyan")


def claim_instance(name, on_activate):
    VAR.mkdir(exist_ok=True)
    lock = QLockFile(str(VAR / (name + ".lock")))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        client = QLocalSocket()
        client.connectToServer(name)
        if not client.waitForConnected(1200):
            raise RuntimeError("已有实例正在启动或无法创建锁文件")
        client.disconnectFromServer()
        return None
    server = QLocalServer()
    server.instance_lock = lock
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def wake():
        while server.hasPendingConnections():
            connection = server.nextPendingConnection()
            connection.close()
            connection.deleteLater()
            on_activate()

    server.newConnection.connect(wake)
    if not server.listen(name):
        raise RuntimeError("无法启动本地实例服务")
    return server


def run():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("轻言")
    app.setQuitOnLastWindowClosed(False)
    check = "--check" in sys.argv
    server = claim_instance(
        "QingyanLocalInput" if not check else "QingyanLocalCheck", lambda: panel.reveal()
    )
    if server is None:
        return 0
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            RotatingFileHandler(
                VAR / ("check.log" if check else "app.log"),
                maxBytes=524288,
                backupCount=3,
                encoding="utf-8",
            )
        ],
    )

    def report(kind, exc, tb):
        log.error("Unhandled application error (%s)", kind.__name__)
        if check:
            app.exit(1)
        else:
            QMessageBox.warning(None, "轻言", "运行时发生异常，请退出后重新启动。")

    sys.excepthook = report
    panel = Panel()
    panel.paused = check
    app.aboutToQuit.connect(panel.shutdown)
    panel.hooks.start()
    log.info("Application starting")
    if check:
        panel.tray.hide()

        def examine():
            if panel.phase == "failed" or panel.hooks.error:
                app.exit(1)
            elif panel.phase == "idle" and panel.hooks.ready.is_set():
                timer.stop()
                result = panel.engine.decode(*load_wav(MODELS / "test_wavs/zh.wav"))
                if "早上9点" not in result or not tagged_assets():
                    log.error("Offline sample check failed")
                    app.exit(3)
                    return
                log.info("Offline sample check passed")
                print("OK: Windows hooks, Qt panel and offline engine")
                app.exit(0)

        timer = QTimer()
        timer.timeout.connect(examine)
        timer.start(100)
        QTimer.singleShot(30000, lambda: app.exit(2))
    else:
        panel.show()
    try:
        return app.exec()
    finally:
        panel.shutdown()
        server.close()
        server.instance_lock.unlock()
        log.info("Application stopped")


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as error:
        if "--check" in sys.argv:
            raise
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            None,
            f"启动失败（{type(error).__name__}）。请确认项目目录可写，或重新运行 setup.cmd。",
            "轻言",
            0x10,
        )
        raise
