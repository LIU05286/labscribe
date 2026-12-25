# LabScribe

## 本机启动与离线演示

- [下载离线演示包](deliverables/LabScribe-demo.zip)，解压后用浏览器打开 review.html。19 条候选记录中有 13 条需重点核对。包内含原始关键帧、补帧、语音转写、评分、实验记录和两组复查日志。浏览器可直接核对、导出 HTML 与进度。Word 和 AI 撰写需要本地服务。
- macOS 准备好依赖后双击根目录的“启动LabScribe.command”，保留终端窗口。正式站 http://127.0.0.1:8765/ ，演示站 http://127.0.0.1:8766/ 。可用 LABSCRIBE_PYTHON 指定 Python。单独启动正式站用 `PYTHONPATH=src:. python3 -m labscribe.desktop`，演示站用 `python3 review_demo.py`。
- 演示站默认加载已保存的识别记录。把 Videos2026-11-23_145600_469.mp4 放在仓库或上一级目录，安装 FFmpeg 后，启动脚本会自动补帧。也可运行 `python3 review_demo.py --video Videos2026-11-23_145600_469.mp4`。追加 `--model 本地视觉模型名` 才会调用本机 Ollama 复查和匹配。
- 离线包由同一视频错时取帧生成，X 开头的 136 张邻帧及局部图未经过视觉模型复判，不计入证据分。相比旧版减少的 3 条提示来自合并规则修正。原始录像和模型权重未打包。

[C 部分工作流程图与评分说明](WORKFLOW.md)

本地 C 部分改版请先看 [修改摘要与启动说明](EDIT_SUMMARY.md)。额外依赖见 requirements-review.txt。可用 python review_demo.py 打开更新后的核对页。

LabScribe Windows x64 工作目录（源码、配置、文档与阶段交付物）。

> **说明**：受 GitHub 单文件 100 MB 限制及隐私保护要求，本仓库**未上传**大体积运行环境、模型权重、示例视频以及本地用户数据（见 `.gitignore`）。除本地视频与用户数据外，其余所有依赖均可通过下文方式直接下载，无需手动编译。完整版本清单与校验信息记录在 [`portable-manifest.json`](portable-manifest.json) 中。

## 目录说明

- `src/`、`host/`、`edge/`：核心代码、主机端处理/报告模块与板端采集脚本
- `configs/`、`contracts/`、`examples/`：配置文件、数据契约与示例
- `tests/`、`evaluation/`：测试与评估脚本
- `deliverables/`：阶段性实跑结果、核对材料与方案文档
- `verify.py`：运行环境自检脚本
- `portable-manifest.json`：便携版依赖版本、官方下载地址与模型 SHA-256 清单
- [UI 开发指南](docs/UI开发指南.md) · [历史测试记录](deliverables/交接报告.md) · [离线演示](deliverables/index.html)

源码版请按下文安装依赖。仅完整 Windows 便携包可双击 LabScribe.exe。分享前请排除 userdata、API Key 和 SSH 私钥。

---

## 缺失大文件下载与放置方式

以下文件在推送时已被 `.gitignore` 忽略，拉取仓库后请按需下载：

### 1. Python 依赖库（替代 `Lib/`，约 772 MB）

包含 `torch_cpu.dll`（250 MB）、`llvmlite.dll`（115 MB）、`cv2.pyd`（86 MB）、`opencv_videoio_ffmpeg510_64.dll`（39 MB）、`torch_cpu.lib`（28 MB）等预编译包。

请准备 **Python 3.12（64 位）** 环境（推荐使用虚拟环境），执行：

```powershell
# 1. 安装 PyTorch CPU 版
pip install torch==2.9.1+cpu --index-url https://download.pytorch.org/whl/cpu

# 2. 安装其余核心依赖（完整精确 wheel 列表见 portable-manifest.json 的 wheels 字段）
pip install openai-whisper==20250625 opencv-python-headless==5.1.0.95 llvmlite==0.50.0 numba==0.68.1 numpy==2.5.5 pillow==13.0.0 tiktoken==0.14.0 requests==2.34.2 tqdm==4.70.1
```

### 2. Whisper `small` 模型权重（`data/models/whisper/small.pt`，约 461 MB）

安装好 `openai-whisper` 后，在仓库根目录运行以下命令自动下载到指定位置：

```powershell
mkdir data\models\whisper -Force
python -c "import whisper; whisper.load_model('small', download_root='data/models/whisper')"
```

下载完成后可核对 SHA-256 校验值（应与 `portable-manifest.json` 一致）：

```powershell
Get-FileHash data\models\whisper\small.pt -Algorithm SHA256
# 期望值：9ECF779972D90BA49C06D968637D720DD632C55BBF19D441FB42BF17A411E794
```

### 3. FFmpeg / FFprobe（`vendor/ffmpeg/bin/`，各约 105 MB）

- 官方下载地址：https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
- 解压后，将压缩包 `bin/` 目录下的 `ffmpeg.exe`、`ffprobe.exe` 放入仓库根目录的：
  ```text
  vendor/ffmpeg/bin/
  ```
- 如果系统 `PATH` 中已安装 `ffmpeg` 和 `ffprobe`，也可省略此步。

### 4. OpenSSH（`vendor/openssh/`，可选）

仅在需要连接 RDK S100 且当前 Windows 未安装/未启用系统 OpenSSH 客户端时需要：

- 官方下载地址：https://github.com/PowerShell/Win32-OpenSSH/releases/download/10.4.0.0p1-Preview/OpenSSH-Win64.zip
- 解压后将 `ssh.exe`、`scp.exe` 等文件放入：
  ```text
  vendor/openssh/
  ```

### 5. 嵌入式 Python 3.12.10（可选，仅还原便携版时需要）

如果你直接使用本机 Python 3.12 或虚拟环境运行源码，则**不需要**此步。如需还原独立便携版根目录的 `python.exe` / `*.dll` / `*.pyd` / `python312.zip`：

- 官方下载地址：https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip
- 解压到仓库根目录后，将 `python312._pth` 配置为：
  ```text
  python312.zip
  .
  Lib\site-packages
  src
  import site
  ```
- 将上述第 1 步的依赖安装到 `Lib\site-packages` 中。

### 6. 未上传的本地视频与用户数据（无法公开下载）

- 示例视频：`Videos2026-11-23_145600_469.mp4`（约 23 MB，及 `userdata/videos/` 下的副本）—— 请使用自己的测试视频或通过网盘/线下渠道获取。
- `userdata/`（约 229 MB）—— 包含本地运行缓存（`cache/`）、日志（`logs/`）、历史会话（`sessions/`）以及可能保存 API Key 的 `settings.json`，出于体积与安全考虑未上传，首次运行时会自动创建。

---

## 环境验证与启动

在仓库根目录执行环境检查脚本（Windows PowerShell）：

```powershell
$env:PYTHONPATH = "src"
python verify.py
```

看到 `LabScribe portable verification passed` 即表示 Python 依赖、`ffmpeg`、`ssh`/`scp` 及 Whisper 模型均已就绪。

启动桌面控制台：

```powershell
$env:PYTHONPATH = "src"
python -c "from labscribe.desktop import main; raise SystemExit(main())"
```
