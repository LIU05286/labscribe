# 多人协作规范

## 仓库初始化后的一次性操作

1. 在 GitHub 创建 **Private** 仓库，不要自动生成 README、LICENSE 或 `.gitignore`。
2. 将占位账号替换为真实 GitHub 用户名或团队名：`.github/CODEOWNERS`。
3. 保护 `main`：禁止直接 push；合并前要求 1 个 approval、CI 通过、分支与主分支同步。
4. 在仓库 Settings 中开启 Issues、Projects 和 Discussions（可选）。
5. 为本机配置 SSH 或 GitHub CLI 登录，再执行首次提交与推送。

```bash
cd labscribe
git add .
git commit -m "chore: initialize project skeleton"
git remote add origin git@github.com:<owner>/<repo>.git
git push -u origin main
```

## 分支模型

采用轻量 trunk-based 流程，不长期维护多人共享的开发分支。

| 分支 | 用途 | 示例 |
| --- | --- | --- |
| `main` | 始终可测试、可演示 | `main` |
| `feat/*` | 新能力 | `feat/edge-motion-sampler` |
| `fix/*` | 缺陷修复 | `fix/asr-timestamp-offset` |
| `hardware/*` | 结构、布线和 BOM | `hardware/top-down-mount` |
| `eval/*` | 数据集与评测 | `eval/fixed-vs-adaptive` |
| `docs/*` | 汇报和说明 | `docs/midterm-slides` |

分支存活时间不超过一周。超过 300 行的改动应拆分为可独立 review 的 PR。

## 提交规范

使用 Conventional Commits：

```text
feat(edge): add adaptive motion sampling
fix(host): align ASR segments before first frame
docs(report): clarify critical-note precedence
test(pipeline): cover orphan critical utterance
```

一个提交只解决一个问题。禁止把格式化、重命名和功能修改混在同一提交中。

## PR 与 Review

- PR 标题使用与提交一致的前缀。
- PR 描述必须写明变更、验证方式和数据安全影响。
- 至少一名同组 reviewer；涉及数据契约时增加另一名消费方 reviewer。
- Reviewer 优先检查：时间戳单位、失败路径、隐私、硬件安全、可复现性。
- 不允许作者自行合并未 review 的 PR。

## 数据契约变更

`contracts/`、`src/labscribe/models.py` 和示例 JSON 必须同步修改。新增字段应提供默认值，避免旧采集包无法导入。删除字段需要 migration note 和消费方确认。

## 测试分层

- 单元测试：采样器、时间轴、配置和 Prompt，不依赖硬件。
- 集成测试：带样例时间轴和 Mock 报告后端。
- 实机测试：摄像头、GPIO、RDK S100 网络和 API，需要在 PR 中附日志或录屏。

## 密钥与媒体

API key 只通过环境变量注入。禁止提交 `.env`、原始音视频、完整实验日志和个人信息。演示数据必须经过脱敏，并尽量使用合成或公开视频。

