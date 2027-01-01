# 第三方来源与许可

Android 离线拼音表由 [jieba](https://github.com/fxsjy/jieba) 的词频、[pypinyin](https://github.com/mozillazg/python-pinyin) 读音和自编常用短语生成。授权和来源见 android/app/src/main/assets/PINYIN-NOTICE.txt，随 APK 提供。

内置 [CED-Tiny](https://huggingface.co/mispeech/ced-tiny) 用于本地笑声识别，采用 [sherpa-onnx 发布的 INT8 版](https://github.com/k2-fsa/sherpa-onnx/releases/tag/audio-tagging-models)。随包附带 Apache-2.0 许可，见 docs/CED-NOTICE.txt。

另行下载的 [Qwen3-ASR-0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B) 由 Qwen 团队发布，采用 Apache-2.0。使用 [Wasser1462 的转换工具](https://github.com/Wasser1462/Qwen3-ASR-onnx)对应的 sherpa-onnx INT8 归档。轻言重新组织模型文件并签名，包内 NOTICE.txt 随附原许可全文，仓库见 docs/QWEN-NOTICE.txt。

可选云端服务使用用户自行提供密钥的[硅基流动音频转写接口](https://docs.siliconflow.cn/docs/api/audio-transcriptions-post)，受提供方的计费与数据条款约束。产品不附带服务密钥，也不分发评测语料。

轻言两个平台内置 **SenseVoiceSmall** 的 sherpa-onnx INT8 转换版本，模型由阿里巴巴 FunAudioLLM / FunASR 团队提供。Copyright © 2023 Alibaba Group. All rights reserved.

- [SenseVoice](https://github.com/FunAudioLLM/SenseVoice) · [FunASR 模型开源协议](https://github.com/modelscope/FunASR/blob/main/MODEL_LICENSE)
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) · Apache-2.0 · [模型和验证样本](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)
- [ONNX Runtime](https://github.com/microsoft/onnxruntime) · MIT
- Windows 通过 [cryptography](https://github.com/pyca/cryptography) 验证签名。模型中心提供的 sensevoice-20240717 参考包与内置模型为同一权重，适用上述模型许可。
- Android 使用 [Kotlin 标准库](https://github.com/JetBrains/kotlin) · Apache-2.0
- Windows 使用 [Python](https://www.python.org/psf/license/)、[PySide6 与 Qt](https://www.qt.io/licensing/open-source-lgpl-obligations)、[NumPy](https://numpy.org/doc/stable/license.html)、[sounddevice](https://github.com/spatialaudio/python-sounddevice)、[PortAudio](https://www.portaudio.com/license.html) 和 [CFFI](https://cffi.readthedocs.io/)。PyInstaller 负责打包。原库的版权及许可归原作者，版本可由 requirements 文件与构建脚本核对。Qt 动态库可从源码构建环境替换后重新打包，使用时请保留各自的许可与声明。
