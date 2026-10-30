# 中期里程碑与排期

以下按 6 个相对周安排，团队可按实际答辩日期平移。

```mermaid
gantt
    title LabScribe midterm plan
    dateFormat  YYYY-MM-DD
    axisFormat  W%V
    section Hardware
    Camera mount and optics      :a1, 2026-11-02, 7d
    Trigger prototype             :a2, after a1, 5d
    Enclosure CAD and print       :a3, after a2, 7d
    section Edge
    Capture baseline              :b1, 2026-11-02, 5d
    Adaptive sampling             :b2, after b1, 7d
    Trigger integration           :b3, after b2, 5d
    section AI and host
    ASR and timeline              :c1, 2026-11-02, 7d
    Prompt and report             :c2, after c1, 7d
    API fallback and review       :c3, after c2, 5d
    section Evaluation
    Dataset construction          :d1, 2026-11-02, 7d
    Fixed vs adaptive benchmark   :d2, after d1, 7d
    Review UI and slides          :d3, after d2, 7d
```

## 周检查点

- **第 1 周**：仓库和契约冻结；每人能独立运行 `make test`；确定真实硬件清单。
- **第 2 周**：单机位画面稳定；边缘产生第一份动态抽帧日志；ASR 产生带时间戳片段。
- **第 3 周**：触发标记贯通到采集；时间轴汇入脚本可用；数据集清单固定。
- **第 4 周**：端到端报告生成；固定/动态抽帧基线数据；外壳首版打印。
- **第 5 周**：真实实验台复测；错误案例分析；核验界面和 PPT 初稿。
- **第 6 周**：冻结演示环境；准备离线录屏与失败回退；全员完成答辩彩排。

## 中期验收指标

- 动态抽帧相对固定 1 fps 至少减少 70% 上传帧数，同时保留全部人工标记事件。
- 关键语音片段与对应图像的时间偏差不超过 2 秒。
- 样例实验报告的结构字段完整率达到 90%，读数字段必须可回链到证据图。
- 断网、ASR 失败和 API 超时均有可演示的降级路径。

