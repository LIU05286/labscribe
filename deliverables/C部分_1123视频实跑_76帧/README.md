# 11 月 23 日视频的 76 帧复跑

2026-12-04 使用原来的变化量和清晰度选择器，从每秒 4 张候选帧中选出 75 张，再保留 82.50 秒的补帧。整段共 76 张，覆盖此前标记的 8 个短动作窗口。复用同一视频已有的 24 条语音转写，重新对齐并生成报告。本次图片编号与 32 帧版不同，报告引用已按本次帧内容重建。

[报告草稿](report.md) · [证据索引](evidence_index.json) · [语音转写](transcript.md) · [待确认项](review.json)

[截图 F001–F020](keyframes-1.jpg) · [F021–F040](keyframes-2.jpg) · [F041–F060](keyframes-3.jpg) · [F061–F076](keyframes-4.jpg)

[F041，82.50 秒](frames/F041.jpg) 为新增证据，可见镊状器材尖端靠近管口处的白色材料。气泡、物料名称、用量等仍需确认。

从 `labscribe-main` 运行下面的命令，可把该视频重跑到新的输出目录。观察 JSON 与此次视频和选帧参数配套。新视频的补帧时间应根据其画面重新选择。

```bash
PYTHONPATH=src python3 -m host.process_video ../Videos2026-11-23_145600_469.mp4 \
  --out artifacts/member-c/replay-76 --title '实验装置操作记录' \
  --max-frames 76 --anchor 82.5 \
  --asr '../deliverables/C部分_1123视频实跑_76帧/asr.json' \
  --observations '../deliverables/C部分_1123视频实跑_76帧/observations.json'
```

[原 32 帧报告](../C部分_1123视频实跑/report.md) · [帧数评测](../C部分_抽帧对照/original-selector-sweep.md)
