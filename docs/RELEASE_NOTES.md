# 轻言 0.6.0 · 可选方言增强与云端轻量模式

[下载 Windows EXE](https://github.com/fengzi5422/Qingyan/releases/download/v0.6.0/Qingyan-0.6.0-windows-x64.exe)　·　[下载 Android APK](https://github.com/fengzi5422/Qingyan/releases/download/v0.6.0/Qingyan-0.6.0-android.apk)

**下载对应平台的一个安装包即可离线听写。** Windows 退出旧版再打开新版。Android 沿用原签名，覆盖安装即可。Windows EXE 未签名，可用 SHA256SUMS.txt 校验。

- 默认内置 SenseVoiceSmall，改善小声录音的检测。Windows 默认 F8，Android 8+ 可用语音键盘，Android 13+ 可保留原键盘并使用悬浮球。
- **增强离线**　打开「模型中心 → 检查更新」下载并切换 Qwen3-ASR 0.6B INT8。也可手动导入本页的 [qymodel 文件](https://github.com/fengzi5422/Qingyan/releases/download/v0.6.0/qwen3-asr-06b-int8.qymodel)。约 941 MiB，预留 2.2 GB 存储和约 2.1 GiB 空闲内存。较慢，适合需要提高部分方言、低音量和复杂背景识别质量的用户。可切回内置。
- **可选云端**　模型中心填写自己的硅基流动 API Key 并同意启用后，松开会发送录音，可能产生费用。支持 Wi-Fi 限制（Android）、失败时本机重试和清除密钥。默认关闭。
- Windows 本机 155 条自然语音，增强模型和内置模型合计字错误率各为 10.73% 和 13.62%。详见[样本范围与分组结果](https://github.com/fengzi5422/Qingyan/blob/v0.6.0/docs/ASR-EVAL.md)。没有覆盖全部方言、真实耳语或苦笑。ARM64 真机及硅基流动付费账号尚未实测。

[使用说明](https://github.com/fengzi5422/Qingyan/blob/v0.6.0/README.md)　·　[第三方许可](https://github.com/fengzi5422/Qingyan/blob/v0.6.0/THIRD_PARTY.md)
