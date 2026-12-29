# 交接

已完成离线识别核心和 Windows 输入层。源码位于 src。测试执行 `.venv\Scripts\python.exe -m pytest -q`。界面需将 Hotkeys 事件排队给主线程，并在退出时调用 close() 释放钩子。
