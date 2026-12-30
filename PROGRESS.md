# 项目进度

## 2026-12-30 · 第十二阶段 · GitHub 0.6.0 正式发布

- [v0.6.0](https://github.com/fengzi5422/Qingyan/releases/tag/v0.6.0) 指向 `8353650`。公开分支和标签的 [Actions 检查一](https://github.com/fengzi5422/Qingyan/actions/runs/52752649415) 与 [检查二](https://github.com/fengzi5422/Qingyan/actions/runs/52752649074) 均通过。
- APK、EXE、源码 ZIP、模型和校验文件在草稿及正式发布阶段均通过本地与 GitHub 的大小及 SHA-256 核对。五个匿名请求均返回 HTTP 206，抽查字节一致。公开更新清单验签成功。用轻言 Windows 更新模块从本地部分文件续传最后 1 MiB，校验整个包后成功导入并复验。
- Android 16 专用模拟器临时调整为 4352 MiB，签名 APK 完成本地导入 Qwen、激活、自检回填和回退。结果见 [Android 验收](docs/ANDROID_TEST.md)。真实付费 API、ARM64 真机和更多方言仍待补测。
- 发布后额外的区域样本重复计时与回归同时运行时，Windows 界面测试超出 3 秒。中止这轮重复计时，保持原阈值独立重跑，51 项 Python 测试、两组 Java 测试、Ruff 和差异检查全部通过。报告采用已完成的三模型完整对比和正式包 130 条复测。

## 2026-12-30 · 第十一阶段 · 0.6.0 发布候选

- 两端新增 QYM2/qwen1 签名、验证、切换与回退，兼容 QYM1。增强包 987028138 字节，Windows 和 Java 安装器已对同一文件完成验签、导入与复核。正式增强包在 Windows 通过 50 条自然录音和 80 条压力样本复测，见 [评测](docs/ASR-EVAL.md)。
- 低音量分帧检测与受限增益。云端使用各自的 API Key，明确启用才上传。Windows DPAPI 和 Android Keystore 保护凭据，支持失败转本地并可切回离线、删除密钥。
- Python 51 项、Java 两组、Ruff、差异检查通过。APK 编译、签名验证、对齐校验和 Windows 独立 EXE 离线自检通过。专用 Android 16 x86_64 模拟器从 0.5.0 覆盖至 0.6.0，保留已安装模型，使用虚构测试值验证云端启用与清除。仅模拟 API 响应，未进行真实账户请求。
- 未完成 ARM64 真机、全部方言和真实耳语与苦笑的场景测试。

## 2026-12-30 · 第十阶段 · 模型对比

- 同机完成 3 个引擎各 155 条自然录音、60 条合成扰动和 20 条非语音对照。[分组结果与复现](docs/ASR-EVAL.md)。
- 综合自然语音、噪声和误写情况，选择 Qwen3-ASR 0.6B INT8 做可选增强模型。内置 SenseVoice 保持默认。测试未使用个人录音或云端账户。
- 计分单测、完整工作区 50 项 Python 测试、Java 会话与模型测试、Ruff 和差异检查通过。

## 2026-12-30 · 第九阶段 · GitHub 0.5.0 正式发布

- [v0.5.0](https://github.com/fengzi5422/Qingyan/releases/tag/v0.5.0) 对应公开提交 `85cb6fa`。已推送公开 main 和本次标签，未推送本机旧标签或旧分支。[自动检查一](https://github.com/fengzi5422/Qingyan/actions/runs/52702238222) 与 [自动检查二](https://github.com/fengzi5422/Qingyan/actions/runs/52702238499) 均通过。
- 五个附件在草稿和公开阶段均逐个核对文件大小、SHA-256，匿名请求均返回 HTTP 206 且抽查字节匹配。公开清单通过验签。Windows 使用更新模块完整下载参考包 239550430 字节，验证、安装、切换和中文样本识别通过。
- Android 本次实测覆盖本地文件选择、同格式模型验签、切换与回退。尚未实测 Android 公网下载及 ARM64 真人听写。专用模拟器已关闭。

## 2026-12-30 · 第八阶段 · 按需更新与发布候选

- 新增签名清单、版本及路径限制、GitHub HTTPS 下载、断点续传、取消与离线回退。语音处理和更新分离。模型中心展示应用升级入口，安装由用户确认。发布脚本核对参考包摘要和 APK 公开验证文件。
- Android 16 模拟器已从文件选择器导入参考包，自检并切换成功，随后自检回退到内置模型。正式 0.5.0 覆盖安装后保留列表，系统设置搜索框可见悬浮球，Gboard 仍选中，静音未插入样本文字。APK v2/v3 签名、原证书、16 KiB 对齐、Java 会话和签名包测试通过。
- EXE 隔离环境自检及验签公钥比对通过。高并发打包期间面板时限用例曾超时，关闭专用模拟器后未更改时限重跑，43 项通过，无跳过，Ruff 及差异检查通过。Windows 暂无代码签名，ARM64 真人语音仍需现场验收。

## 2026-12-30 · 第七阶段 · 模型管理

- 两端新增签名数据包、离线导入、安装校验、试跑后切换和内置回退。生成与内置同权重的参考包，Windows 已完成导入、真实样本解码、重载和回退。
- Python 38 项通过、Ruff 检查和格式通过，Java Session 与 PackStore 测试通过，安卓版编译、签名和对齐通过。模拟器验证和在线检查留待下一阶段。

## 2026-12-30 · 第六阶段 · 安卓悬浮输入

- 专用 Android 16 模拟器缩小至 540×1080，系统实际使用 2 GiB RAM。调试包经过 AudioRecord 采集后用内置中文 WAV 代替静音，向另一个包的 EditText 提交一次，光标前后英文保留，Gboard 未切换。短按、上滑和移动光标后未追加文字。见 docs/ball.png。
- 编译成功，Java 行为测试通过。Windows 测试在模拟器首次启动的高负载期间超时一次，负载下降后原时限重跑 36 项通过，Ruff 和差异检查通过。尚未验收 ARM64 真人语音。

## 2026-12-29 · 第一阶段

已在本机 Python 3.12 独立环境安装依赖，校验并解包 SenseVoice INT8。核心与语音测试 12 项通过。5.592 秒中文样本在模型加载后单次 CPU 识别约 0.18 秒，不含麦克风开关、界面和写入。自动与指定普通话均有同音词误识。

## 2026-12-29 · 第二阶段

实现 Windows 全局键鼠钩子、字符回填与保护逻辑。验证钩子可安装和退出，覆盖 UTF-16 代理对、短按、长按、修饰键和 Esc。下一阶段做桌面集成。

## 2026-12-29 · 第三阶段交付

- 完成面板、浮窗、托盘、单实例唤醒、安装与双击启动。已核对 Windows 本机 Qt 渲染截图。
- 24 项测试通过，无跳过。Ruff 检查及格式检查通过。覆盖中英文模型样本、44.1 和 48 kHz 输入重采样、短按与长按分流、提前松键、取消、焦点保护、剪贴板忙和设备断开。
- 运行 `setup.cmd --dev`、`启动轻言.cmd --check` 及无控制台 pythonw 自检成功。实机打开并关闭默认 MME 与 WASAPI 设备，未启动现场录音。
- Windows 桌面回填测试先因前台不属于测试控件而停止。获得焦点后，用模拟长按与官方中文样本跑通识别、浮窗、SendInput 和 Qt 输入框读回比对。脚本位于 `tests/desktop_check.py`。
- 交付为本地源码、独立运行环境和启动脚本，未安装开机自启。实声与第三方应用验收见 TASKS.md。

## 2026-12-29 · 第四阶段 · Windows 与 Android 0.2.0

- Windows x64 单文件 EXE 已生成。最初模拟的 LOCALAPPDATA 目录未创建，导致自检失败，已修复构建脚本的目录准备过程。在系统 PATH、无 PYTHONPATH、独立用户目录下复测 EXE，Qt、按键钩子与模型样本识别成功。没有 Windows 代码签名证书。
- Android 发布版完成编译、Lint Vital、签名 v2/v3 校验及 16 KiB 对齐检查。Gradle 首次联网补齐缺失的检查组件后，最终 APK 已离线重建。安装包只声明 RECORD_AUDIO 权限。
- 专用 Android 12 x86_64 模拟器完成安装和覆盖安装，内置中文 WAV 解码成功。输入法在系统搜索框写入标点并删除一字，静音和取消未误写。实机麦克风录音及 ARM64 端到端尚待验证。测试模拟器已关闭。
- Python 36 项测试通过，Ruff 检查与格式检查通过，Java Session 用例通过。发布前校验会拒绝本地环境、签名、录音、个人配置等路径并检查 APK 资产与 ABI。
- 成品位于 dist。GitHub CLI 未登录，仓库无远端，未上传。源码与版本发布流程见 docs/RELEASE.md。

## 2026-12-29 · 第五阶段 · GitHub 首次发布

- 公开仓库为 [fengzi5422/Qingyan](https://github.com/fengzi5422/Qingyan)，默认分支为 main。公开历史使用 GitHub 隐私邮箱，四次提交的文件树与原版一一对应。首次发布工作区的 github-main 跟踪 origin/main，原始 main 和标签仅保存在本机。
- [v0.2.0](https://github.com/fengzi5422/Qingyan/releases/tag/v0.2.0) 已作为最新正式版发布。Windows EXE、Android APK、源码 ZIP 和 SHA256SUMS.txt 四个附件的大小和 SHA-256 均与本地一致。匿名请求全部返回 HTTP 206，内容比对通过。
- 本地 Python 36 项测试、Ruff 检查和格式检查、Java Session 用例、APK v2/v3 签名及 16 KiB 对齐检查均通过。[首轮 GitHub Actions](https://github.com/fengzi5422/Qingyan/actions/runs/52543114806) 成功。Windows EXE 仍未签名，Android 真人语音及 ARM64 真机验收待完成。
