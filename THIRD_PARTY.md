# 第三方来源与许可

轻言两个平台内置 **SenseVoiceSmall** 的 sherpa-onnx INT8 转换版本，模型由阿里巴巴 FunAudioLLM / FunASR 团队提供。Copyright © 2023 Alibaba Group. All rights reserved.

- [SenseVoice](https://github.com/FunAudioLLM/SenseVoice) · [FunASR 模型开源协议](https://github.com/modelscope/FunASR/blob/main/MODEL_LICENSE)
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) · Apache-2.0 · [模型和验证样本](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)
- [ONNX Runtime](https://github.com/microsoft/onnxruntime) · MIT
- Windows 通过 [cryptography](https://github.com/pyca/cryptography) 验证签名。模型中心提供的 sensevoice-20240717 参考包与内置模型为同一权重，适用上述模型许可。
- Android 使用 [Kotlin 标准库](https://github.com/JetBrains/kotlin) · Apache-2.0
- Windows 使用 [Python](https://www.python.org/psf/license/)、[PySide6 与 Qt](https://www.qt.io/licensing/open-source-lgpl-obligations)、[NumPy](https://numpy.org/doc/stable/license.html)、[sounddevice](https://github.com/spatialaudio/python-sounddevice)、[PortAudio](https://www.portaudio.com/license.html) 和 [CFFI](https://cffi.readthedocs.io/)。PyInstaller 负责打包。原库的版权及许可归原作者，版本可由 requirements 文件与构建脚本核对。Qt 动态库可从源码构建环境替换后重新打包，使用时请保留各自的许可与声明。
