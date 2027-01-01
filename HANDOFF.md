# 交接

[Android 0.7.1](https://github.com/fengzi5422/Qingyan/releases/tag/v0.7.1) 已发布，标签指向 `d2389de`。已通过 [模拟器验收](docs/ANDROID_TEST.md)，完成 APK 与校验清单的匿名下载抽查，见 [发布记录](PROGRESS.md)。保留 0.7.0 双端清单和原 Qwen 包。下阶段优先复测 ARM64 实机录音和不同厂商的侧边手势。

上次工作为 [云端和本地四模型评测](docs/ASR-CLOUD.md)。两款本地以中断后完整轮次为准，云端断点续测跳过已经提交的请求。项目缓存仍在时，可用报告末尾的汇总命令直接复核，不必再调用收费 API。后续需重点补测真实耳语、自然苦笑与 Android 真机网络延迟。

增强识别评测见 [ASR-EVAL](docs/ASR-EVAL.md)。仅使用公开语料，原始录音和本机评测缓存不进入交付物。

本地新增 Android 13+ 悬浮输入和双端模型管理，调试版验收见 [安卓测试](docs/ANDROID_TEST.md)。不要发布调试 APK。维护者须同时离线备份 .signing 内的模型签名私钥，源码仅携带公开验证文件。

## 当前交付

Windows 和增强模型已在 [GitHub Releases](https://github.com/fengzi5422/Qingyan/releases/tag/v0.7.0) 发布 0.7.0，本地成品在 dist。默认极速模式在本机运行 SenseVoice。高精度模式可下载 Qwen3-ASR 0.6B INT8。云端轻量模式需用户自己提供硅基流动密钥，首次推荐 TeleSpeechASR。Windows 入口仍为根目录的 `启动轻言.cmd`。交付状态以 [PROGRESS](PROGRESS.md) 最新一节为准。

### 发布交接

当前 Android 补丁通过 GitHub 手动覆盖安装。增强包最低应用版本为 0.6.0。上次联合发布的五个附件已核对，v0.7.0 发布标签指向 `32ac478`，不要移动该标签。后续按 [发布手册](docs/RELEASE.md) 构建。优先在 ARM64 真机补验大模型内存、切换、方言和真实耳语。云端测试请使用获准的专用账号及非敏感语料。

构建和导出详见 [docs/RELEASE.md](docs/RELEASE.md)。本机 D 盘已有 Python 3.12、项目 .venv、JDK 21、SDK 36、Gradle 8.13 及模型。Android 源码在 android/app，两个平台的构建工具在 tools。后续覆盖安装必须复用本机 `.signing` 中的密钥与密码文件，建议加密离线备份，绝不能加入源码或共享压缩包。导出 ZIP 不含私钥。

公开仓库为 [fengzi5422/Qingyan](https://github.com/fengzi5422/Qingyan)，首次推送的 [GitHub Actions 检查](https://github.com/fengzi5422/Qingyan/actions/runs/52543114806) 已通过。后续优先用 Android 真机验收连续听写、焦点切换和语音识别准确度。

本机请在 `github-main` 继续开发，使用 `git push origin HEAD:main` 推送。原始 `main` 和本地标签保留了私人提交身份，禁止直接推送。公开的四次提交逐次核过文件树，代码一致。公开版 v0.2.0 对应 `7b6f84c`，在首次发布的本地环境可用 `refs/published/v0.2.0` 查询。新克隆的项目使用远端标准分支 `main`。

## 恢复开发

PowerShell 切到项目根目录。新检出时运行 `.\setup.cmd --dev`。安装时使用项目内临时目录，避免向空间紧张的系统盘写入大量下载缓存。当前机器的虚拟环境基于 D 盘 Miniconda 的 py12，换机后重新创建，不复制原有 .venv。

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:PYTHONUTF8 = "1"
$env:TEMP = "$PWD\.cache\temp"
$env:TMP = $env:TEMP
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests tools
.\.venv\Scripts\ruff.exe format --check src tests tools
.\.venv\Scripts\python.exe tools\build_android.py --test-only
& '.\启动轻言.cmd' --check
git status --short --branch
```

默认测试使用合成信号和模型自带音频。模型未安装时涉及模型的用例会跳过，需在完整交付前用本机模型重跑并核对无跳过。开发调试可用 `.\.venv\Scripts\python.exe -m qingyan`。

## 桌面回填复验

在未锁屏的 Windows 桌面执行 `.\.venv\Scripts\python.exe tests\desktop_check.py`，必要时点击它创建的空白测试框。脚本模拟长按状态并使用中文样本，仅在测试框独占焦点时走真实 SendInput，读回文字并比对。若前台被抢占则保护性停止。脚本不会发送全局快捷键，也不会启动真实录音。

下一轮现场检查可先在面板试说，再打开空白记事本，分别验证 F8、右键和空格短按与长按、Esc、切走焦点、暂停、退出及重复启动。查看 `var/app.log` 和 `var/check.log` 诊断错误。请不要把本地配置、日志、模型、语音或私人文本加入提交。

## 已知边界

尚未对本人实声、物理按键持续按压、多种第三方输入框逐一验收。当前没有实时逐字上屏。浏览器内部焦点、系统权限、输入法和目标应用对模拟输入的处理都会影响回填。设备热插拔后建议重新启动。Android 模拟器的音频已禁用，实际声音测试不可由样本自检代替。
