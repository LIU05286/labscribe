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

