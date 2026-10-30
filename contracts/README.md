# Data contracts

`timeline.schema.json` 是边缘端与主机端之间的交换契约；`report.schema.json` 约束报告生成元数据。

规则：

- 所有相对时间单位为秒，类型为 number。
- 帧路径使用相对于实验目录的 POSIX 路径。
- 人工触发或最高优先语音使用 `critical: true`，报告链路不得丢弃。
- 新增字段必须提供默认值；重命名字段必须同时更新生产方、消费方和示例。

