# Evaluation workspace

本目录负责基准集、抽帧成本、关键事件覆盖率和人工核验。真实实验数据与下载视频不得提交到仓库。

## 1. 构建基准集

```bash
python evaluation/build_dataset.py \
  --urls evaluation/urls.example.txt \
  --out data/raw/benchmark \
  --download
```

只保留有明确授权或公开许可、去字幕、无个人隐私的实验视频。`urls.example.txt` 仅为格式示例。

## 2. 对比固定抽帧与动态抽帧

```bash
python -m evaluation.compare_sampling \
  --timeline artifacts/experiment-001/timeline.json \
  --duration 600 \
  --fixed-interval 1.0 \
  --out artifacts/experiment-001/sampling-comparison.json
```

报告至少包含：

- 固定策略帧数、动态策略帧数、减少比例。
- 按每帧 Token 预算估算的视觉 Token 成本。
- 人工标注关键事件的召回率与时间偏移。
- 模糊帧率、ROI 覆盖率、API 平均延迟。
- 典型漏检案例与原因。

## 3. 人工核验

核验界面应在同一屏内并排展示报告段落、时间戳、全景关键帧和 ROI。任何读数字段都必须能回链到证据；无法回链的内容不得计入正确率。

