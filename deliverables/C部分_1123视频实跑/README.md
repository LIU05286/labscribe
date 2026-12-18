# 11 月 23 日实验视频实跑

输入为 [原视频](../../Videos2026-11-23_145600_469.mp4)，时长 154.6 秒。全片按每秒 4 个候选画面扫描，从 618 个候选画面里选出 32 张关键帧。本机运行 whisper.cpp，得到 24 条带时间戳的转写。用关键帧和转写整理出 9 条观察，再由程序检查证据编号并生成报告。

| 文件 | 内容 |
| --- | --- |
| [实验报告草稿](report.md) | 操作、现象、原图和转写链接，以及待确认项 |
| [语音转写](transcript.md) 和 [音频](audio.wav) | 逐段原始识别文本和可回听的音频 |
| [时间轴](timeline.json) 与 [对齐结果](aligned.json) | 帧与语音时间，以及按时间匹配的证据编号 |
| [实际实验记录](lab_note.json) | 结构化事件和证据编号 |
| [证据索引](evidence_index.json) 与 [待确认项](review.json) | 证据位置、待确认问题和核验状态 |
| [观察输入](observations.json) | Codex 对照帧和转写整理的观察，用于重跑报告 |

这次报告由 Codex 在会话中整理观察，再由本地命令生成。报告 API 模式已经接入命令，但这次运行使用的是观察 JSON。读不到的用量、试剂名、气体身份及实验结果留作待确认。

## 重跑这一份

在 `labscribe-main` 目录运行。用新的输出目录，以便保留本次结果。

```bash
PYTHONPATH=src python3 -m host.process_video ../Videos2026-11-23_145600_469.mp4 \
  --out artifacts/member-c/replay --title '实验装置操作记录' \
  --whisper-cli runtime/member-c-asr/whisper-cli \
  --whisper-model runtime/member-c-asr/ggml-small-q5_1.bin --language auto \
  --observations ../deliverables/C部分_1123视频实跑/observations.json
```

观察 JSON 对应这次视频和这组抽帧参数。换视频或参数后，需要重新整理观察，避免沿用同名但指向不同内容的证据编号。通用命令和 API 参数见 [主机工具说明](../../labscribe-main/host/README.md)。
