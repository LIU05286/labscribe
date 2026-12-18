# Host / server runtime

## 音频提取与转写

系统需要 `ffmpeg`；Whisper CLI 需要安装 OpenAI Whisper 或兼容的命令行工具。

```bash
python host/transcribe.py \
  --media data/raw/experiment-001.mp4 \
  --out artifacts/experiment-001 \
  --model small \
  --language zh
```

输出 `audio.wav` 与 `asr.json`。`asr.json` 的片段包含相对音频开始的秒数；如果视频与实验启动并非同一时刻，应在汇入时应用偏移量。

Paraformer 等云端 ASR 可按同一结构输出：

```json
[
  {"start_s": 12.0, "end_s": 16.0, "text": "加入 5 克试剂", "critical": false}
]
```

## 汇入统一时间轴

```bash
python host/ingest.py \
  --frames artifacts/edge-session-001/frames.jsonl \
  --asr artifacts/experiment-001/asr.json \
  --experiment-id exp-001 \
  --title "滴定实验" \
  --operator "member-c" \
  --audio-offset 0 \
  --out artifacts/experiment-001/timeline.json
```

构建后会立即执行契约校验。随后可用：

```bash
labscribe build-report \
  --timeline artifacts/experiment-001/timeline.json \
  --out artifacts/experiment-001/report \
  --attach-images
```

`--attach-images` 会优先附加 `critical` 帧，默认最多 12 张，避免请求体积失控。OpenAI-compatible 服务地址、模型和密钥通过命令行及 `LABSCRIBE_API_KEY` 配置。

# 从现成视频生成实验报告

在项目根目录运行，使用 Python 3.11+、FFmpeg 和 FFprobe。当地有 Whisper 权重与 `whisper-cli` 时，可离线提取关键帧并转写音频。

```bash
PYTHONPATH=src python3 -m host.process_video "/path/to/video.mp4" \
  --out artifacts/my-video-run \
  --whisper-cli runtime/member-c-asr/whisper-cli \
  --whisper-model runtime/member-c-asr/ggml-small-q5_1.bin --language auto
```

输出路径每次应为新目录。默认从每秒 4 个候选画面选出最多 32 张，兼顾时间覆盖、变化量和清晰度。可用 `--max-frames` 调整张数，用 `--anchor 23.5` 留下指定时刻的近邻帧，可传多个。选出的图片是原分辨率；时间对齐精度受四分之一秒采样间隔限制。运动分数也会受到镜头运动影响。

已有带时间戳的转写时，用 `--asr /path/to/asr.json` 代替 Whisper 模型参数。没有传转写或模型时只保存可用音频，状态会记为 `audio_extracted` 或 `no_audio`。输出包含关键帧、音频（若存在）、实验时间轴和运行元数据。

在第一条命令加上 `--report-model "$LABSCRIBE_MODEL" --base-url "$LABSCRIBE_BASE_URL"`，并在环境中设置 `LABSCRIBE_API_KEY`，即可一次完成视频处理和结构化报告生成。该端点须支持图片和 JSON 输出；选定的关键帧、转写以及可选的 `--reference` 文本会发送到该端点。

已有整理好的事实时，可以用同一个命令加 `--observations`，或从既有运行目录重新生成报告：

```bash
PYTHONPATH=src python3 -m host.report_video artifacts/my-video-run \
  --observations /path/to/observations.json
```

报告含带链接的观察、证据索引、实际实验记录和待确认项。检查引用存在性后，实验者仍需结合原片确认这些引用是否支持结论。真实样例见 [C 部分实跑说明](../deliverables/C部分_1123视频实跑/README.md)。


## 双机位与本地模型

从项目根目录运行。两个目录分别包含 timeline.json 和其中引用的图片。已有对齐数据时跳过视频处理。只有一份公共录音时只给 A 做转写。B 有独立音轨时可以同样加 Whisper 参数。

```bash
PYTHONPATH=src python3 -m host.process_video A.mp4 --out artifacts/cam-a \
  --whisper-cli runtime/member-c-asr/whisper-cli \
  --whisper-model runtime/member-c-asr/ggml-small-q5_1.bin
PYTHONPATH=src python3 -m host.process_video B.mp4 --out artifacts/cam-b
```

先启动自己的本地多模态服务，设置 LABSCRIBE_MODEL 为实际服务的模型 ID。下方地址是示例。需要鉴权时配置 LABSCRIBE_API_KEY，否则使用占位值 local。选中的图片、文字和可选参考文本会发到指定地址。

```bash
PYTHONPATH=src python3 -m host.report_video artifacts/cam-a \
  --camera-b artifacts/cam-b --offset-b 0 --tolerance 2 \
  --base-url http://127.0.0.1:8000/v1 --model "$LABSCRIBE_MODEL" \
  --batch-size 6 --output artifacts/review
```

单机位去掉 --camera-b、--offset-b 和 --tolerance。B 时间加上 offset-b 得到 A 时间，例如同一动作在 A 第 10 秒、B 第 8 秒，填 2。需事先确认两路时钟，程序不估计时钟漂移。每批默认最多 6 张图，模型上下文不足时调小。可选 --reference 接收纯文本，只用于模型参考。没有实现 PDF 或仪器数据解析。

- report_video.py 调度。lab_note.py 校验文件并在每个输入目录写 evidence_index.json、aligned.json、transcript.md。请使用可写的运行副本，重复运行会更新同名文件。
- observation_extractor.py 独立请求各路的图片、时间和语音，校验图片编号、逐帧理由及数值。protocol.py 加入可选背景。输出 extracted_A.json 和 extracted_B.json。
- confidence.py 计算逐事实的逐帧等级和机位等级，输出 scored_A.json、scored_B.json。
- evidence_fusion.py 筛选同类且最近引用时间差在容差内的候选。模型模式用一次或多次纯文本请求判断同义、矛盾和不确定。文件模式按相同 subject 匹配，优先时间最近的一对，value 不一致时交人核对。不能自动消除同一机位跨批次的重复陈述。
- lab_note.json 保存合并结果，views 保留分机位原文和分数。sources.json 记录各路证据索引和本机路径。review.json 列出优先核对的问题。report.meta.json 记录来源模式和时间参数。
- review_html.py 和 review.html 生成独立的 draft_report.html。用浏览器打开核对，确认、保留或排除每一项后，再下载最终 HTML。可打印为 PDF。markdown_report.py 兼容原单机位默认输出。

离线复现模拟双路，使用已有标注，不请求模型。

```bash
D="deliverables/C部分_报告核对/模拟双路"
PYTHONPATH=src python3 -m host.report_video "$D/A" --camera-b "$D/B" \
  --observations "$D/A/observations.json" --observations-b "$D/B/observations.json" \
  --simulation --tolerance 3 --output artifacts/replay
```

[查看样例和核对说明](../deliverables/C部分_报告核对/README.md)
