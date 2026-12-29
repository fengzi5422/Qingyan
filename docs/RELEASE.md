# 轻言构建与 GitHub 发布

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
- Android 工具准备官方 AAR 和模型，执行纯 Java 行为测试、Gradle 发布编译和 Lint Vital，使用 apksigner 签名并验证 16 KiB 对齐。依赖预热后可加 `--offline` 让 Gradle 仅使用缓存。仅运行 Java 测试可加 `--test-only`。
- 输入法应用 ID 为 `app.qingyan.voice`，发布版 versionCode 为 2。每次新版需提升 versionCode，并同步修改 Gradle、两个 build 脚本和 `src/qingyan/release.py` 中的版本名。
- Windows 使用 PyInstaller，Android 通过 GitHub 官方 Release 下载 [sherpa-onnx 2.0.4](https://github.com/k2-fsa/sherpa-onnx/releases/tag/v2.0.4)。构建脚本验证 AAR 与模型摘要。Android 语音条基于 [Android 输入法接口](https://developer.android.com/develop/ui/views/touch-and-input/creating-input-method)。

## 保存 Android 签名

第一次构建时 `tools/build_android.py` 在本地生成 `.signing/qingyan.p12` 和 `.signing/password.txt`。**请将这两个文件一起加密离线备份**。密钥用于用户安装升级，换机应在构建前恢复。不要把项目工作目录整体打包、同步到共享盘或把签名材料提交到 Git。源码 ZIP 不包含这两个文件。仅从源码重新生成的密钥不能覆盖已有安装。

0.2.0 发布证书的 SHA-256 指纹为 `e4b8dfb5ad84845c2b36ca58585039444eff7254893f5b7af561bef1359ea966`。

## 导出资料

两端成品生成、源码提交且工作区干净后执行以下命令。

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m qingyan.release
Get-FileHash dist\*.exe,dist\*.apk,dist\*.zip -Algorithm SHA256
```

导出工具检查 Git 文件清单、APK 资产和两种 ABI、EXE 文件头，并用 git archive 从 HEAD 生成源码 ZIP，最后写入 `dist/SHA256SUMS.txt`。只分发以下四个文件。

| 文件 | 用途 |
| --- | --- |
| Qingyan-0.2.0-windows-x64.exe | Windows 便携版 |
| Qingyan-0.2.0-android.apk | Android 签名安装包 |
| Qingyan-0.2.0-source.zip | 不含模型、签名材料、缓存的源码 |
| SHA256SUMS.txt | 三个文件的校验值 |

## 发布到 GitHub

使用 GitHub CLI 登录后，核对 `git remote -v` 和 `gh auth status`。首次建仓可使用下方示例，默认可见性为私有。已有远端时只需推送到已核对的仓库。发布前先检查个人信息、所选可见性和[第三方声明](../THIRD_PARTY.md)。以下命令会向远端发送内容。

```powershell
gh repo create Qingyan --private --source . --remote origin --push
git push origin v0.2.0
gh release create v0.2.0 --verify-tag --draft --title "轻言 0.2.0" --notes-file docs/RELEASE_NOTES.md dist/Qingyan-0.2.0-windows-x64.exe dist/Qingyan-0.2.0-android.apk dist/Qingyan-0.2.0-source.zip dist/SHA256SUMS.txt
```

命令适用于保留本地标签的原 Git 仓库。下载 ZIP 后自行建仓时须先提交源码并在正确提交上创建版本标签。草稿核对通过后在 GitHub 发布。仓库内的工作流只运行源码检查，不接收签名文件，也不会自动上传安装包。
