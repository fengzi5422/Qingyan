# 轻言 0.2.0

- Windows 10/11 x64 下载 EXE，双击后在输入框内按住 F8 说话。可改成鼠标右键或空格，Esc 取消。
- Android 8.0+ 的 arm64-v8a 和 x86_64 设备下载 APK。打开轻言，按提示允许麦克风、启用并选中轻言语音。底部按住说话，向上滑动取消。
- 两端内置阿里巴巴 FunAudioLLM / FunASR 团队的 SenseVoiceSmall 离线模型，使用 sherpa-onnx 进行本地识别，无需账号。Windows 发布包暂无代码签名。请核对 SHA256SUMS.txt。
- Windows 已通过独立程序自检。安卓已在 Android 12 x86_64 模拟器验证安装、样本识别、输入法切换和跨应用文字操作。请在实际使用的手机和应用中先试说。
