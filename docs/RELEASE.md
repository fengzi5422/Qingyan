# 轻言构建与 GitHub 发布

## Android 0.7.1 单平台补丁

仅构建正式 APK。两端上次联合发布为 0.7.0，Windows、增强模型和签名清单仍使用该版本。下方双平台导出命令保留给联合发布，不能用于此次补丁。先执行环境准备与测试，再运行 `python tools/build_android.py`。有完整缓存时可加 `--offline`。拼音表随源码分发，只有重新生成词表时才需要在项目虚拟环境安装 `jieba==0.42.1` 和 `pypinyin==0.55.0`，执行 `python tools/pinyin_lexicon.py`。

- 核对版本号 0.7.1、versionCode 8、包名、正式签名证书、两种 ABI 和 16 KiB 对齐。复核内置模型、验签公钥、拼音表与许可，执行 [Android 验收](ANDROID_TEST.md)。
- 对 `dist/Qingyan-0.7.1-android.apk` 计算 SHA-256，单独生成 `dist/android-071/SHA256SUMS.txt`。此次草稿和正式发布均只核对这两个附件。Windows 下载指向原 0.7.0。不要分发样本调试包。
- 下文的五件套和签名清单步骤仅适用联合发布。再次联合发布前请同步修改双端版本号及 `src/qingyan/release.py` 内的版本标识。

## 环境与产物

建议在 Windows x64、Python 3.12、JDK 21、Android SDK Platform 36、Build Tools 36.0.0 上构建。Gradle Wrapper 固定为 8.13，Android Gradle Plugin 为 8.13.0。配置 JAVA_HOME 和 ANDROID_HOME 或 ANDROID_SDK_ROOT。创建构建环境时需联网，运行成品无需联网。

在仓库根目录执行以下 PowerShell 命令。若未装 uv，可在常规 Python 虚拟环境内使用 `python -m pip install -r requirements-build.txt`。

```powershell
.\setup.cmd --dev
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\.cache\uv"
$env:TEMP = "$PWD\.cache\temp"
$env:TMP = $env:TEMP
uv pip install --python .venv\Scripts\python.exe -r requirements-build.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests tools
.\.venv\Scripts\ruff.exe format --check src tests tools
.\.venv\Scripts\python.exe tools\build_windows.py
.\.venv\Scripts\python.exe tools\build_android.py
```

- Windows 工具生成单文件 EXE，独立进程只用系统 PATH，在隔离的数据目录中启动 Qt、注册禁用状态的全局按键钩子并识别内置中文样本。自检成功后自动退出。未配置 Authenticode 证书。
- 两端同时打包 CED-Tiny、类别表和许可，构建工具准备并校验文件。Android 工具准备官方 AAR 和模型，执行纯 Java 行为测试、Gradle 发布编译和 Lint Vital，使用 apksigner 签名并验证 16 KiB 对齐。依赖预热后可加 `--offline` 让 Gradle 仅使用缓存。仅运行 Java 测试可加 `--test-only`。
- 输入法应用 ID 为 `app.qingyan.voice`，0.7.0 发布版 versionCode 为 7。每次新版需提升 versionCode，并同步修改 Gradle、两个 build 脚本和 `src/qingyan/release.py`、`packs.py` 和 `PackStore.java` 中的版本名。
- Windows 使用 PyInstaller，Android 通过 GitHub 官方 Release 下载 [sherpa-onnx 2.0.4](https://github.com/k2-fsa/sherpa-onnx/releases/tag/v2.0.4)。构建脚本验证 AAR 与模型摘要。Android 语音条基于 [Android 输入法接口](https://developer.android.com/develop/ui/views/touch-and-input/creating-input-method)。

## 保存 Android 签名

第一次构建时 `tools/build_android.py` 在本地生成 `.signing/qingyan.p12` 和 `.signing/password.txt`。**请将这两个文件一起加密离线备份**。密钥用于用户安装升级，换机应在构建前恢复。不要把项目工作目录整体打包、同步到共享盘或把签名材料提交到 Git。源码 ZIP 不包含这两个文件。仅从源码重新生成的密钥不能覆盖已有安装。

0.2.0 发布证书的 SHA-256 指纹为 `e4b8dfb5ad84845c2b36ca58585039444eff7254893f5b7af561bef1359ea966`。

## 应用与模型分别更新

本版使用独立的模型发布私钥 `.signing/model-release.pem`，请和 APK 签名材料一起加密离线备份。Git 只保存验签用的公开文件 `updates/verify.der`。不得向 GitHub、CI、聊天窗口或日志传递签名材料。换机先恢复私钥，不重新初始化。普通开发者只构建 EXE、APK 或运行测试时无需模型私钥。

在项目根目录运行，需已设置 PYTHONPATH。维护者发布前确认模型许可、来源、架构、分词表、语言及两端样本准确度，使用全新且唯一的小写模型 ID。不要给未经验证的外部数据签名。

```powershell
.\.venv\Scripts\python.exe -m tools.prepare_eval qwen
.\.venv\Scripts\python.exe tools\model_release.py --release 0.7.0 --engine qwen1 --id qwen3-asr-06b-int8 --source .cache\bench\qwen
```

1. 命令生成 dist 内的模型包和 updates/stable.txt。应用首次发布用应用标签，后续**仅更新模型**可传 `--separate`，`--release` 仍填最新应用版本。将包作为名为 `models-<id>` 标签的独立 GitHub Release 附件，标为非最新应用版本。检查附件后将新清单提交到 main，已安装的 0.6.0 用户下次主动检查即可获取。
2. 使用 HTTPS 拉取签名清单，仅接受本项目的固定下载路径。文件采用两行头部，第一行为 Base64 签名，第二行为 ASCII 字段，换行用 LF。模型包依固定顺序存储每个文件的原始字节，各文件长度与摘要均在签名范围内。检查清单的应用版本、模型 ID、包长度、摘要、资源标签和最低版本。使用系统或库提供的 SHA256withRSA 验签。
3. 支持旧版 QYM1/sv1 和 QYM2/qwen1。增强包包含三个 ONNX、三个分词文件及许可文本，最低版本 0.6.0。更换推理框架时，先实现和测试适配器，升级应用版本和兼容性规则，再发布模型。发布后需在 Windows 和 Android 各测试一次从旧版覆盖升级、离线启动、模型中心手动检查、下载断点恢复、签名拒绝、切换与回退。更新请求与语音任务分离。云端转写仅在用户明确选择后可用。

## 导出资料

两端成品生成、源码提交且工作区干净后执行以下命令。

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m qingyan.release
Get-FileHash dist\*.exe,dist\*.apk,dist\*.zip -Algorithm SHA256
```

导出工具检查 Git 文件清单、APK 资产和两种 ABI、EXE 文件头，并用 git archive 从 HEAD 生成源码 ZIP，最后写入 `dist/SHA256SUMS.txt`。本次仅分发以下五个文件。

| 文件 | 用途 |
| --- | --- |
| Qingyan-0.7.0-windows-x64.exe | Windows 便携版 |
| Qingyan-0.7.0-android.apk | Android 签名安装包 |
| Qingyan-0.7.0-source.zip | 不含模型、签名材料、缓存的源码 |
| qwen3-asr-06b-int8.qymodel | 可选 Qwen3-ASR 0.6B INT8 增强模型，约 941 MiB |
| SHA256SUMS.txt | 以上四个文件的校验值 |

## 发布到 GitHub

仓库为 [fengzi5422/Qingyan](https://github.com/fengzi5422/Qingyan)，默认分支为 `main`。发布前核对 `git remote -v`、`git status -sb` 和 `gh auth status`。请先检查版本号、提交身份、工作流结果、[第三方声明](../THIRD_PARTY.md) 和五个附件的校验值。

首次发布使用的工作区保留了两份历史。本地 `github-main` 跟踪 `origin/main`。本地原始 `main` 和 `v0.2.0` 含有个人邮箱，不应上传。公开版本与本地原始版本的文件树完全相同。请勿在这个工作区执行 `git push --all`、`git push --tags` 或镜像推送。新克隆的仓库直接使用公开的 `main` 分支。

下例用于后续新版本。仅在需要对外发布时执行，运行前用本次实际版本替换占位符，先完成构建和导出，更新首页链接及发布说明。已发布的标签请保留原样。

```powershell
$version = '<新版本号>'
$repo = 'fengzi5422/Qingyan'
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw '请先填写版本号' }
git fetch origin main
if ($LASTEXITCODE) { throw '无法获取公开分支' }
git merge-base --is-ancestor origin/main HEAD
if ($LASTEXITCODE) { throw '请从最新公开分支发布' }
git tag -a "v$version" -m "轻言 $version"
if ($LASTEXITCODE) { throw '请检查标签' }
git push --atomic origin HEAD:refs/heads/main "refs/tags/v$version"
if ($LASTEXITCODE) { throw '请检查推送结果' }
gh release create "v$version" --repo $repo --verify-tag --draft --title "轻言 $version" --notes-file docs/RELEASE_NOTES.md "dist/Qingyan-$version-windows-x64.exe" "dist/Qingyan-$version-android.apk" "dist/Qingyan-$version-source.zip" dist/qwen3-asr-06b-int8.qymodel dist/SHA256SUMS.txt
```

核对草稿的附件名称、大小和 GitHub 返回的 SHA-256，确认下载地址与 README 一致后再发布。用未登录的请求验证 APK、EXE 是否可下载。仓库内的工作流只运行源码检查，不接收签名文件，也不会自动上传安装包。
