# 技术决策

## 2026-12-29

- 首发 Windows 桌面版，Python 3.12、PySide6、sounddevice、sherpa-onnx。无需显卡或云端密钥。
- 使用 SenseVoice 多语言 INT8，启动时加载，松开后整段识别，减少运行依赖。准确度以真实场景复核为准。
- 默认 F8，短按回放原键。键鼠触发后才申请录音，避免空闲采集。
