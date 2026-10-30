# LabScribe

面向湿实验的异步多模态记录与报告生成助手。系统按以下链路工作：

> 摄像头与麦克风 -> RDK S100（CPU 边缘计算） -> 主机/服务器 -> 多模态大模型 -> 结构化实验记录

仓库当前提供的是**可运行的软件骨架与基线算法**。真实摄像头、GPIO 脚踏开关、RDK S100 边缘程序和云端 API 需要各组在目标硬件上接入。

## 核心能力

- 自适应抽帧：平缓期低频、剧烈变化期高频、人工触发时立即抓拍。
- 画质与缓冲区治理：启动预热、丢帧清缓冲、拉普拉斯清晰度过滤、ROI 裁切。
- 时间轴对齐：图像帧、语音转写片段和人工关键标记统一到相对实验时间。
- 可替换报告后端：默认离线 Mock 报告，可切换到任意 OpenAI-compatible 多模态 API。
- 多人协作：按硬件、边缘端、AI 与后端、评测验证拆分目录和代码所有权。

## 快速开始

要求 Python 3.11+。核心流水线只依赖标准库。

```bash
cd labscribe
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
make test
make demo
```

`make demo` 会生成：

- `artifacts/demo/timeline.json`：合成实验时间轴。
- `artifacts/demo/report.md`：离线生成的结构化实验报告。
- `artifacts/demo/report.meta.json`：报告后端与输入摘要。

## 常用命令

```bash
# 运行测试
make test

# 使用离线 Mock 后端生成报告
labscribe build-report \
  --timeline examples/demo_timeline.json \
  --out artifacts/report \
  --provider mock

# 使用 Qwen-VL、DeepSeek 或其他 OpenAI-compatible 服务
export LABSCRIBE_API_KEY="..."
labscribe build-report \
  --timeline artifacts/demo/timeline.json \
  --out artifacts/report \
  --provider openai \
  --base-url "$LABSCRIBE_BASE_URL" \
  --model "$LABSCRIBE_MODEL"

# 查看配置与契约
labscribe validate --config configs/default.toml
```

## 目录结构

```text
.github/          Issue/PR 模板、CI、CODEOWNERS
configs/          运行时配置
contracts/        JSON Schema 数据契约
docs/             架构、协作、排期、汇报与硬件文档
edge/             RDK S100 采集、GPIO 触发与板端运行脚本
host/             ffmpeg、ASR 与时间轴汇入脚本
hardware/         机位、光学、BOM 与 3D 打印设计说明
evaluation/       数据集构建、抽样成本与效果评测
src/labscribe/    共享模型、配置、对齐、Prompt 与报告流水线
tests/            无硬件可运行的单元测试
```

## 四人责任区

| 角色 | 责任目录 | 主要交付 |
| --- | --- | --- |
| 成员 A | `hardware/` | 俯拍机位、补光、拾音、脚踏开关、3D 打印外壳 |
| 成员 B | `edge/` | RDK S100（CPU）环境、动态抽帧、ROI 与资源优化 |
| 成员 C | `host/`、`src/labscribe/report/` | ASR、图文对齐、模型 API 与报告生成 |
| 成员 D | `evaluation/`、`docs/presentation.md` | 数据集、成本/准确率评测、核验界面与答辩材料 |

详细分工、分支规范和合并要求见 [docs/collaboration.md](docs/collaboration.md) 与 [docs/team.md](docs/team.md)。

## 项目进度与汇报

课程中期汇报、最终汇报和每周进度统一记录在 [`docs/progress/`](docs/progress/README.md)：

- [进度看板](docs/progress/status.md)：阶段、四人工作流、风险和待补证据。
- [中期汇报](docs/progress/midterm.md)：PPT 结构、Demo、指标和答辩口径。
- [最终汇报](docs/progress/final.md)：结项交付、结果、限制和复盘。
- [项目综述与中期规划原文](docs/progress/source/01-project-overview-and-midterm-plan.md)：第一份完整项目文档。

## 数据与隐私

- 原始视频、音频、截图和模型密钥不得提交到 Git。
- `data/raw/`、`artifacts/`、`runtime/` 已加入 `.gitignore`。
- API 密钥只通过环境变量或本机 `.env` 注入；`.env.example` 仅保留空值模板。
- 对外演示前，应移除实验人员面部、试剂标签和未公开实验参数。

## 当前边界

- `edge/capture_runner.py` 需要安装 `.[edge]` 并可访问摄像头。
- `host/transcribe.py` 需要系统安装 `ffmpeg` 与 Whisper CLI，或替换为 Paraformer 客户端。
- RDK S100 上的轻量 YOLO、板端 Whisper 和长时间 H.264 软编码属于后续适配项，必须先完成 CPU 占用、帧率与温度实测，不应在未验证时宣称已完成。
- 离线 Mock 报告只用于打通结构，不代表真实模型准确率。

