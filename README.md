# 轻言 · Windows 与 Android 离线语音输入

把光标放进输入框，按住说话，松开输入。**两个发布包均内置 SenseVoiceSmall 模型**，无需账号、API 密钥或二次下载。语音在本机 CPU 上识别，不保存录音，不会自动按回车发送消息。

## 下载安装

[**下载 Windows EXE**](https://github.com/fengzi5422/Qingyan/releases/download/v0.2.0/Qingyan-0.2.0-windows-x64.exe)　·　[**下载 Android APK**](https://github.com/fengzi5422/Qingyan/releases/download/v0.2.0/Qingyan-0.2.0-android.apk)　·　[全部版本](https://github.com/fengzi5422/Qingyan/releases)

| 平台 | 版本 0.2.0 | 使用方式 |
| --- | --- | --- |
| Windows 10/11 x64 | `Qingyan-0.2.0-windows-x64.exe`，约 219 MiB | 单文件，双击启动，无需 Python。 |
| Android 8.0 及以上，arm64-v8a 或 x86_64 | `Qingyan-0.2.0-android.apk`，约 289 MiB | 安装后打开「轻言」，按屏幕引导完成设置。 |

APK 已用项目本地发布密钥签名。EXE 暂无 Windows 代码签名，系统可能提示未知发布者。请从可信来源获取文件，并使用 [SHA-256 校验清单](https://github.com/fengzi5422/Qingyan/releases/download/v0.2.0/SHA256SUMS.txt) 对照校验值。

## Android 手机

1. 打开轻言。点击「样本自检」可先用内置中文音频测试识别，无需打开麦克风。
2. 根据引导允许麦克风，在系统输入法管理页启用「轻言语音」，再回到轻言点「去切换」，选中该输入法。
3. 点进输入框，按住底部的「按住说话」，显示「正在聆听」后开口。松开提交，向上滑出按键并松开取消。每次最长 20 秒。
4. 语音条下方可输入标点、空格、删除文字或收起键盘。点「换键盘」即可切回日常输入法。

<img src="docs/android.png" alt="安卓首次设置与试写" width="300"> <img src="docs/ime.png" alt="安卓系统搜索框中的轻言语音键盘" width="300">

轻言按 Android 输入法方式工作，只在键盘区域显示。APK 只申请麦克风权限，无网络、无障碍或跨应用悬浮窗权限。切换输入框、收起键盘或移动光标会取消正在处理的输入。系统标记的密码框停用语音。请避免在敏感字段内使用。真机表现受系统输入法策略、麦克风和内存影响。

## Windows 电脑

1. 双击 **Qingyan-0.2.0-windows-x64.exe**，等待出现「就绪」。首次启动需要一点时间解包模型。源码版可使用 **启动轻言.cmd**。
2. 第一次可按住面板里的 **按住试说**。松开后只在「最近一次」显示文字，方便检查麦克风和识别效果。
3. 打开记事本，点击空白区域。按住 **F8** 等浮窗出现，试说“明天下午三点开会”，松开后保持光标不动，直到文字出现。录音期间按 **Esc** 取消。
4. 在「触发按键」里可改成鼠标右键、中键、两个侧键、空格或 F1 至 F12。选项立即保存。按住达到阈值后才打开麦克风，建议看到「正在聆听」再开口。
5. 关闭窗口会收进系统托盘。点击托盘图标或再次启动可以打开面板。需要临时使用原快捷键时选择「暂停快捷键」。彻底退出请点「退出轻言」。

![轻言控制面板](docs/panel.png)

## 调到顺手

| 选项 | 适用场景 |
| --- | --- |
| 长按时长 | 默认 260 毫秒。想更快可选 160 毫秒，空格容易误触可选 380 或 500 毫秒。 |
| 麦克风 | 默认跟随程序启动时的系统设备。也可手选 MME 或 WASAPI。热插拔后若列表没有更新，请退出并重新启动。 |
| 自动识别 | 支持普通话、粤语、英语、日语、韩语。也可固定语言。同音词、专名和混合语种仍可能出错。 |
| 直接输入 | 默认通过 Windows 发送 Unicode 文字，保留原剪贴板。 |
| 粘贴 | 针对不处理字符注入的编辑器。会用识别内容覆盖剪贴板，再发送 Ctrl+V。 |
| 仅预览 | 只更新面板中的可编辑文字，需要时手动复制。 |
| 显示录音浮窗 | 在鼠标所在屏幕下方显示录音状态和音量，不主动抢输入焦点。 |

![录音反馈](docs/overlay.png)

短按会在松开时回放原键，已有 Ctrl、Alt、Shift 或 Win 组合键通常直接放行。选右键会影响右键拖拽，选空格会影响持续按空格、游戏操作等。此类场景建议使用独立功能键或暂停快捷键。一次录音上限 90 秒，达到后自动结束。上一段识别完成、状态回到就绪后可开始下一段。

## 输入范围和隐私

- 适用于能接收普通模拟键盘输入的桌面编辑器、网页和聊天框。应用接收按键后未必会显示文字，尤其是管理员窗口、受保护控件、远程桌面、游戏或自定义编辑器。Windows 会限制不同权限进程之间的输入。[Microsoft SendInput 说明](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput)
- 在录音或识别期间单击、另行按键或切换到其他控件，应用可能只留下预览。面板里的识别结果可以校对、复制、清空。焦点保护以 Windows 窗口和控件句柄为依据，无法识别同一浏览器窗口内所有网页逻辑焦点变化。请勿在密码或敏感输入框使用。
- 待机时麦克风关闭。按键监听只用于判断触发、取消及用户是否进行了其他操作，不保存输入历史。应用不写入录音或转写文件，最近一次文字保留在面板内存中。点击复制或使用粘贴模式后，系统剪贴板及其历史功能可能保留文字。
- EXE 的配置与滚动日志保存在 `%LOCALAPPDATA%\Qingyan\`，源码版保存在项目的 `var/` 目录。文件分别为 `settings.json`、`app.log` 和 `check.log`。

## 从源码安装与排查

Windows 源码版需要 uv 或 Python 3.12 x64。项目目录需要可写，建议至少预留 2 GB。双击 `setup.cmd` 安装独立环境、下载并校验模型、运行启动自检。首次启动源码版缺少环境或模型时也会调用该脚本。移动目录后应在新位置重建 .venv。

- **没有录到声音**　检查系统输入设备和 Windows「隐私和安全性 → 麦克风」的桌面应用访问权限。切换麦克风后按住试说，观察音量条。
- **识别有字却未写入**　先确认光标，再试记事本。特定程序可切换到粘贴或仅预览模式。程序提示已发送仅表示系统接收了输入事件。
- **模型加载失败**　发布版请检查剩余空间和文件校验值。源码版退出后运行 `setup.cmd`。安装器优先复用本地通过校验的压缩包，损坏时重新下载。
- **看不到面板**　再次双击启动入口唤醒现有实例。运行 `启动轻言.cmd --check` 可单独检查 Qt、按键钩子和模型，完成后自动退出。
- **开发交接**　见 [构建与发布](docs/RELEASE.md)、[HANDOFF.md](HANDOFF.md)、[架构说明](ARCHITECTURE.md)、[任务清单](TASKS.md) 和 [项目进度](PROGRESS.md)。

## 模型来源

模型由阿里巴巴 FunAudioLLM / FunASR 团队提供。详见 [第三方来源与许可](THIRD_PARTY.md)。

使用 [sherpa-onnx 的 SenseVoice INT8 模型包](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2) 和 [SenseVoice Python 接口](https://k2-fsa.github.io/sherpa/onnx/sense-voice/python-api.html)。项目不在 Git 中分发模型或测试音频。模型安装目录保留上游 README 和 LICENSE。再分发前请核对 [SenseVoice 原项目](https://github.com/FunAudioLLM/SenseVoice) 与 [模型包所指向的许可说明](https://github.com/modelscope/FunASR#license)。
