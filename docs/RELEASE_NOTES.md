# 轻言 0.7.0 · 三种识别模式与轻声优化

[下载 Windows EXE](https://github.com/fengzi5422/Qingyan/releases/download/v0.7.0/Qingyan-0.7.0-windows-x64.exe)　·　[下载 Android APK](https://github.com/fengzi5422/Qingyan/releases/download/v0.7.0/Qingyan-0.7.0-android.apk)

**首次使用只需下载对应平台的一个安装包。** Windows 退出旧版后打开新版。Android 可直接覆盖安装。已安装 0.6.0 增强包的用户无需重新下载模型。

- **极速模式** 默认本机离线，内置 SenseVoice。Windows 按住 F8 说话，Android 可用语音键盘或 Android 13+ 悬浮球。常说中文或粤语，可在 Windows 主面板或 Android 模型中心指定语言。
- **高精度模式** 适合方言和带笑听写。在「模型中心」检查更新、下载并选择 Qwen3-ASR 0.6B INT8，也可[下载增强包](https://github.com/fengzi5422/Qingyan/releases/download/v0.7.0/qwen3-asr-06b-int8.qymodel)后导入。约 941 MiB，请预留 2.2 GB 存储和 2.1 GiB 空闲内存。
- **云端轻量模式** 需要在「模型中心」填写自己的硅基流动 API Key 并同意启用。首次推荐 TeleSpeechASR，保留原有用户的选择。松开后上传录音，可能产生费用。切回本地会清除密钥。
- 录音在本机自动增益、抑制稳定底噪并过滤明显的纯笑声。实测 4 段纯笑声拦截 3 段，68 段含台词语音均未被过滤。整句重复笑声可能被过滤，真实耳语和部分方言仍需复核。详见[本地回归报告](https://github.com/fengzi5422/Qingyan/blob/v0.7.0/docs/ASR-07.md)。

Android 沿用原发布签名。Windows EXE 无代码签名，可用本页 SHA256SUMS.txt 核对下载。Android 16 x86_64 模拟器已由 0.6.0 覆盖升级。受宿主机内存限制，升级后的试写和模式切换未完成验收。ARM64 真机和新版云端付费请求未复测。

[使用说明](https://github.com/fengzi5422/Qingyan/blob/v0.7.0/README.md)　·　[第三方许可](https://github.com/fengzi5422/Qingyan/blob/v0.7.0/THIRD_PARTY.md)
