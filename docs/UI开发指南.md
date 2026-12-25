# LabScribe UI 迭代开发指南

本文档仅面向 **前端 / UI 迭代**，不涉及边缘端采集、算法或后端逻辑。项目采用 **零构建、零外部前端依赖** 的单文件内联方案（原生 HTML + CSS + ES6），无需安装 Node.js、npm 或任何打包工具即可修改与运行。

---

## 一、UI 文件范围（改什么 / 别动什么）

### 可以修改的文件（共 4 个）

| 文件路径 | 作用 | 说明 |
| --- | --- | --- |
| `src/labscribe/console_page.py` | **桌面控制台主页面** | 整个页面写在 Python 变量 `CONSOLE_PAGE = r"""..."""` 中。包含顶部栏、Session 列表、新建实验（本地视频/双机位/RDK 实时）、实验详情与日志、设置弹窗（多模型商卡片与模型目录）。 |
| `host/review.html` | **交互式证据核验页模板** | 用于「原子事实与交互核验」模式（含单/双机位）。同时也通过内部的 `buildFinalDoc()` 函数生成最终报告 `final_report.html`。 |
| `src/labscribe/review.py` | **只读证据核验页模板** | 用于「标准科学报告」模式，页面写在 `_PAGE = """..."""` 中（左侧 Markdown 报告，右侧代表帧/ROI/旁白）。 |
| `deliverables/index.html` | **离线演示入口页** | 点击控制台右上角「离线演示」打开的静态说明页（可选美化）。 |

### 请勿改动的文件
- `src/labscribe/console.py`、`pipeline.py`、`preferences.py`、`desktop.py` 等后端文件（如确需新增字段/接口，请先与后端同学对齐）。
- `host/*.py`（`review_html.py` 等调度与注入逻辑）。
- `userdata/`（本地实验数据与密钥）、`vendor/`、`Lib/`、`data/`。

---

## 二、本地预览与调试方式

### 1. 修改 `console_page.py` 或 `review.py`
1. 在浏览器控制台右上角点 **「退出」**。
2. 重新双击 `LabScribe.exe`（或双击后在浏览器按 **`Ctrl+F5`** 强制刷新）。
   - 若想在终端看后端日志，可在 `LabScribe-windows-x64` 目录下运行：
     ```powershell
     .\python.exe -m labscribe.desktop
     ```

### 2. 修改 `host/review.html`（无需重启软件、无需重跑大模型）
修改完模板后，运行下面这条命令，即可用**已有数据**重新渲染所有历史实验的 `review.html` 与离线演示页，然后在浏览器按 **`Ctrl+F5`** 刷新即可：

```powershell
@'
import json, shutil
from pathlib import Path
from host.review_html import render

def rerender(folder: Path):
    note_p, meta_p, src_p = folder/'lab_note.json', folder/'report.meta.json', folder/'sources.json'
    if not (note_p.is_file() and meta_p.is_file() and src_p.is_file()):
        return False
    note = json.loads(note_p.read_text(encoding='utf-8'))
    info = json.loads(meta_p.read_text(encoding='utf-8'))
    sources = json.loads(src_p.read_text(encoding='utf-8'))
    indexes = {cam: row['index'] for cam, row in sources.items()}
    roots = {cam: (Path(row['root']) if Path(row['root']).is_absolute() else (folder/row['root']).resolve()) for cam, row in sources.items()}
    render(folder, note['experiment'], info, note['events'], indexes, roots)
    return True

for f in [*(d for d in Path('userdata/sessions').iterdir() if d.is_dir()),
          Path('deliverables/C部分_报告核对'),
          Path('deliverables/C部分_报告核对/模拟双路')]:
    if rerender(f):
        if f.parent.name == 'sessions' and (f/'review.html').is_file():
            shutil.copy2(f/'draft_report.html', f/'review.html')
        print('已重新渲染:', f)
'@ | .\python.exe -B -
```

### 3. 可选：快速检查 JS 语法（如本机装了 Node.js）
```powershell
# 检查控制台 JS
.\python.exe -B -c "from labscribe.console_page import CONSOLE_PAGE; print(CONSOLE_PAGE.split('<script>',1)[1].rsplit('</script>',1)[0])" | node --check

# 检查交互核验页 JS
$h = Get-Content host\review.html -Raw -Encoding UTF8; (($h -split '<script>',2)[1] -replace '</script>.*$','').Replace('__DATA__', '{}') | node --check
```

---

## 三、页面结构速览

### 1. 控制台主页面（`console_page.py`）
- **顶部 Header**：品牌标题、`正式版` 徽标、`离线演示`（`/demo/`）、`设置`、`退出`。
- **左侧 Sidebar（`aside`）**：`实验 Session` 标题 + `+ 新建` 按钮；历史 Session 卡片列表（标题、状态徽标、模式/双机位标记、Session ID、非运行中显示 `删除`）。
- **右侧 Main**：
  - **新建实验卡片（`#create-card`）**：
    - Tab 1：**上传本地视频**（多选导入视频、机位 A 下拉框、抽帧位置；选 RDK 时展开板端 SSH/目录；勾选「启用双机位」展开机位 B、`offset_b`、`tolerance`）。
    - Tab 2：**RDK 实时摄像头**（每实验独立的 RDK SSH 地址、板端项目目录、机位配置、采集时长）。
    - 共用表单：实验名称、操作者、报告后端（模型商）、使用模型、报告模式。
  - **实验详情卡片**：5 阶段进度条（`capture` / `transcribe` / `timeline` / `report` / `review`）、错误提示、操作按钮区（`打开证据核验页`、`查看最终报告`、`查看报告`、`查看 Timeline`、`从失败阶段继续`、`删除此实验`）、运行日志黑框。
- **设置弹窗（`#settings-dialog`）**：仿 DeepSeek Harness 双栏风格：
  - 左栏：`通用设置`、`模型`。
  - 右栏（`模型`）：已添加模型商卡片（绿点就绪态、`默认` 徽标、`编辑` 内联展开 API 密钥 / 折叠式 API 地址 / 模型目录行编辑 / `↻ 获取模型列表` 搜索勾选面板 / `+ 添加模型` / `取消 & 保存`），底部虚线 `+ 添加模型提供商`。

### 2. 交互式证据核验页（`host/review.html`）
- **顶部 Header**：Logo、`导入进度`、`保存进度`、`预览报告`、`生成最终报告`。
- **主区左侧**：分类筛选（全部 / 未处理 / 疑点 / 器材与材料）、批量操作栏（全选 / 一键确认 / 保留疑点 / 排除）、可勾选的记录列表。
- **主区右侧**：单/双机位并排证据对照（可点缩略帧切换、点大图弹窗放大、附语音转写引用）、正文编辑框、核对备注、单条操作按钮（排除 / 保留疑点 / 确认并继续）。
- **最终报告页（`buildFinalDoc()` 生成）**：点击「生成最终报告」后直接保存并跳转；顶部含 `返回核验页`、`下载 HTML`、`打印 / 存为 PDF`；未核对项会单独归入末尾「待核对记录（未人工确认）」。

---

## 四、必须保留的接口与数据契约

修改 HTML/CSS 样式和交互布局时，请**不要破坏**以下占位符和接口调用：

### 1. 控制台 HTTP API（`console_page.py`）

| 方法与路径 | 用途 | 关键请求 / 返回字段 |
| --- | --- | --- |
| `GET /api/settings` | 读取设置与模型商目录 | 返回 `active_provider`、`enabled_providers`、`remember_api_key`、`providers`、`profiles`（仅含 `has_key`/`key_hint`，**无明文密钥**） |
| `POST /api/settings` | 保存/增删模型商与通用设置 | 支持 `remember_api_key`、`add_provider`、`remove_provider`、`provider`、`set_active`、`api_key`、`clear_api_key`、`base_url`、`models`（`[{id, name}]`）、`model` |
| `POST /api/providers/models` | 拉取模型商 `/models` 列表 | 请求 `{provider, base_url, api_key}`（密钥留空时后端自动用已保存密钥）；返回 `{models: [{id, name}], total}` |
| `GET /api/videos` | 获取已导入视频列表 | 返回 `{videos: [{name, label}]}` |
| `POST /api/videos?name=...` | 导入视频 | 二进制请求体（`application/octet-stream`），返回 `{name, label}` |
| `GET /api/sessions` | 获取 Session 列表（每 2.5s 轮询） | 返回 `{sessions: [...]}` |
| `POST /api/sessions` | 创建并启动实验 | 请求 `{title, operator, provider, model, report_mode, capture_mode, ...}`；本地视频带 `source` 及可选 `source_b`/`offset_b`/`tolerance`；RDK 带 `board`/`remote_dir`（实时模式额外带 `board_config`/`duration`） |
| `GET /api/sessions/<id>` | 获取单个 Session 状态 | 含 `state`、`stages`、`artifacts`、`error`、`dual_camera`、**`has_final_report`**（控制「查看最终报告」按钮是否可点） |
| `DELETE /api/sessions/<id>` | 删除非运行中 Session | 运行中会返回 400 |
| `POST /api/sessions/<id>/retry` | 从失败阶段继续 | 仅 `failed` / `pending` 可用 |
| `GET /api/sessions/<id>/log` | 读取末尾运行日志 | 返回 `{log}` |
| `GET /sessions/<id>/files/<path>` | 读取实验产物 | 如 `review.html`、`final_report.html`、`report/scientific.md`、`report.md`、`timeline.json` |
| `POST /api/sessions/<id>/final-report` | 保存最终报告 HTML | 请求体为完整 HTML 文本（`text/html;charset=utf-8`），由 `host/review.html` 调用 |
| `GET /demo/<path>` | 打开离线演示静态文件 | 白名单只读路由，默认 `/demo/` 指向 `deliverables/index.html` |
| `POST /api/shutdown` | 关闭桌面后台进程 | 仅本机回环可调用 |

### 2. 模板占位符与数据结构
- **`host/review.html`**：
  - 必须保留 `const D=__DATA__;`（`review_html.py` 用字符串替换注入 JSON）。
  - `localStorage` 键名 `labscribe:${D.id}` 与 `state` 结构（`{id, rows: [{text, status, note}], title, author, purpose, result}`）建议保持不变，否则旧进度 JSON 将无法导入。
  - `status` 仅允许 `''`（未处理）、`'ok'`（已确认）、`'hold'`（保留疑点）、`'drop'`（已排除）。
- **`src/labscribe/review.py`**：
  - 必须保留 6 个占位符：`__TITLE__`、`__EXPERIMENT__`、`__PROVIDER__`、`__COUNT__`、`__REPORT__`、`__EVIDENCE__`。

---

## 五、推荐的 UI 迭代方向

1. **视觉统一与精致度**：
   - 将控制台与核验页的配色、圆角、阴影、字体层级进一步统一（目前控制台偏深海蓝 `#173d63`，核验页偏青绿 `#006b5a`，设置弹窗偏中性极简灰黑）。
   - 用轻量内联 SVG 图标替换 `🗑`、`↻` 等原生 emoji，在不同 Windows 字体下更一致。
2. **只读核验页 Markdown 渲染**：
   - `src/labscribe/review.py` 左侧目前用 `<pre>` 显示原始 Markdown；可加入极简内联 Markdown 渲染（标题、加粗、列表、表格），提升「标准科学报告」观感。
3. **最终报告排版与打印体验**：
   - 优化 `host/review.html` 中 `.paper` 与 `@media print` 样式（页边距、标题层级、图片排版、避免条目在分页处被截断），使打印/导出 PDF 更像正式实验报告。
4. **交互效率**：
   - 为核验页增加键盘快捷键（如 `↑/↓` 切换条目、`Enter` 确认）。
   - 为「新建实验」卡片增加更清晰的表单校验提示与加载动画。

---

## 六、注意事项（避坑清单）

1. **禁止引入外部 CDN**：`review.html`、`final_report.html` 和控制台都要求**完全离线可用**（包括断网答辩），不要引入 Google Fonts、CDN 图标库或外链 JS/CSS。
2. **Python 字符串转义**：`console_page.py` 使用 `r"""..."""`，正文中**绝对不要**出现连续三个双引号 `"""`。
3. **防止 XSS**：所有来自后端、文件名、语音转写或大模型生成的文本，写入 `innerHTML` 前必须经过 `esc(...)` 转义，或改用 `textContent`。
4. **不要回显明文密钥**：设置页只能展示 `key_hint`（脱敏提示），不要尝试在前端保存或暴露明文 API Key。
5. **分享代码前注意脱敏**：交接或打包发给队友时，**不要附带 `userdata/` 目录**（内含实验视频和 `settings.json` 中的密钥）。

---

## 七、提交前自查清单

- [ ] 修改 `console_page.py` 后重启 `LabScribe.exe` 并 `Ctrl+F5`，页面无报错（F12 Console 无红字）。
- [ ] 设置弹窗：能切换「通用设置 / 模型」、展开编辑、添加/移除提供商、增删模型行。
- [ ] 新建实验：能切换「上传本地视频 / RDK 实时摄像头」，双机位开关展开正常。
- [ ] Session 列表：`+ 新建` 正常展开表单，非运行中项可正常 `删除`。
- [ ] 交互核验页：勾选批量确认/排除正常；点「生成最终报告」能直接跳转至 `final_report.html`，且返回控制台后「查看最终报告」按钮变为可点击。
- [ ] 运行 `.\python.exe -B -m unittest discover -s tests` 全部通过。
