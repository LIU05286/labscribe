# Contributing

本仓库采用短分支、小 PR、至少一名同组 reviewer 的协作方式。完整的角色边界、提交规范和合并要求见 [docs/collaboration.md](docs/collaboration.md)。

## 开始开发

```bash
git switch -c feat/<area>-<short-description>
python -m pip install -e ".[dev]"
make test
```

分支前缀：

- `feat/`：新功能。
- `fix/`：缺陷修复。
- `docs/`：文档与汇报材料。
- `hardware/`：硬件结构、布线与 BOM。
- `eval/`：数据集、指标与评测结果。
- `chore/`：构建、依赖和工程维护。

## 合并前检查

- [ ] 变更范围与对应 Issue 一致。
- [ ] 新增核心逻辑包含单元测试。
- [ ] `make test` 和 `make lint` 通过。
- [ ] 不包含密钥、原始实验媒体和大体积模型文件。
- [ ] 修改数据契约时同步更新 `contracts/`、示例和消费方。
- [ ] 至少一名非作者完成 review。

