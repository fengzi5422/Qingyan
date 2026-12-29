# 交接

## 当前交付

Windows 首版已完成。项目名为轻言，入口是根目录的 `启动轻言.cmd`，本机 D 盘工作区已准备好环境和离线模型。无需后台服务器、账号或密钥。先读 [README](README.md) 和 [PROGRESS](PROGRESS.md)。

## 恢复开发

PowerShell 切到项目根目录。新检出时运行 `.\setup.cmd --dev`。安装时使用项目内临时目录，避免向空间紧张的系统盘写入大量下载缓存。当前机器的虚拟环境基于 D 盘 Miniconda 的 py12，换机后重新创建，不复制原有 .venv。

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:PYTHONUTF8 = "1"
$env:TEMP = "$PWD\.cache\temp"
$env:TMP = $env:TEMP
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\ruff.exe format --check src tests
& '.\启动轻言.cmd' --check
git status --short --branch
```

默认测试使用合成信号和模型自带音频。模型未安装时涉及模型的用例会跳过，需在完整交付前用本机模型重跑并核对无跳过。开发调试可用 `.\.venv\Scripts\python.exe -m qingyan`。

## 桌面回填复验

在未锁屏的 Windows 桌面执行 `.\.venv\Scripts\python.exe tests\desktop_check.py`，必要时点击它创建的空白测试框。脚本模拟长按状态并使用中文样本，仅在测试框独占焦点时走真实 SendInput，读回文字并比对。若前台被抢占则保护性停止。脚本不会发送全局快捷键，也不会启动真实录音。

下一轮现场检查可先在面板试说，再打开空白记事本，分别验证 F8、右键和空格短按与长按、Esc、切走焦点、暂停、退出及重复启动。查看 `var/app.log` 和 `var/check.log` 诊断错误。请不要把本地配置、日志、模型、语音或私人文本加入提交。

## 已知边界

尚未对本人实声、物理按键持续按压、多种第三方输入框逐一验收。当前没有实时逐字上屏。浏览器内部焦点、系统权限、输入法和目标应用对模拟输入的处理都会影响回填。设备热插拔后建议重新启动。
