# LabScribe C 部分修改摘要

基于 LIU05286/labscribe 的 main 提交 28b029b787858f2de2998a018a046f9edf0cb656。本次更新包含源码，保留原快速科学报告和旧样例。尚未重新构建 Windows 便携程序。

## 先体验

使用 Python 3.12，在解压后的项目根目录运行以下命令。Windows 可用 py -3.12 代替 python。

```bash
python -m pip install -r requirements-review.txt
python review_demo.py
```

默认打开错时双路样例。加 --single 打开单机位。样例使用原有事实标注，模拟双路来自同一个视频。默认不请求模型。核对后可下载 Word、导出 HTML、保存 JSON。需试用 AI 撰写时，在已启动的本地 Ollama 服务上选择实际安装的模型，运行 python review_demo.py --model 模型ID。演示文件位于 userdata/review-demo。按 Ctrl+C 关闭演示服务。

## 新视频

按 README.md 准备原项目的视频处理、Whisper 和模型环境，再安装 requirements-review.txt。便携版须将额外依赖装入同一个运行环境。源码启动可在 PowerShell 运行以下命令。

```powershell
$env:PYTHONPATH="src;."
python -m labscribe.desktop
```

macOS 或 Linux 用 PYTHONPATH=src:. python3 -m labscribe.desktop。选择支持多图输入的模型，上传一段或两段视频，选择「核对后生成科学报告」。快速科学模式仍为一次生成，只读核验，适合短录像。双路和附件使用核对模式。原项目自带的静态 HTML 是历史版本，体验本次修改请用 review_demo.py。

核对模式会先检查模型能否读出随机五位数字。之后完成抽帧、转写、分批事实提取、补帧和双路合并。进入核对页，逐项确认、排除或保留疑点。有疑问的记录不能一键确认。点击预览，填写实验目的，选择 AI 撰写科学章节并检查引用。模型写作可跳过。修改事实、状态或目的后，已有生成章节会清除，请重新生成。

## 修改清单

| 模块 | 改动与使用边界 |
|---|---|
| src/labscribe/report/scientific.py、pipeline.py、cli.py | 两种模式都保护 critical 和 anchor。默认预算 0 按时间跨度每约两秒一张、至少 26 张计算，不足时全保留。用户设定上限时，保留标记后按时段优先选择 ROI、运动和清晰度较好的画面。标记数超预算时优先保留标记。预算仅计主画面。长视频建议手动设预算，避免单次上下文过长。 |
| host/observation_extractor.py | 每批默认 6 图，相邻批共享 1 帧，按语音区间和一秒余量匹配。携带上一批最近两条陈述。对共享证据且主体、值、单位等一致的重复项合并。不同措辞仍可能重复。 |
| host/assist.py、host/report_video.py | 对疑点或低支持记录按时间顺序每路默认复查最多 4 项。首先取前后 0.5 秒，仍缺直接支持时再取前后 2 秒。每轮最多两张原图和一张变化最大区域的裁剪图。裁剪不是手部检测，镜头移动可能影响结果。无可读原视频时无法补帧。 |
| host/confidence.py、host/evidence_fusion.py | 保留 0、1、2 三级支持度和每机位最高分，补充亮度、边缘变化、直接画面数量、时间点、口述与前后画面一致性。评分用于核对排序和提示，未经概率校准。模型可能未提供一致性。冲突双方保留，补帧不会改变原事件匹配时间。 |
| host/assist.py、src/labscribe/pipeline.py | 上传双视频时可用音频包络互相关估计 B 的固定偏移。使用开头最多 180 秒，搜索范围上限 30 秒且不超过短录音的三分之一。声音不明确时沿用手动值并记日志。不能校正长时间的时钟漂移。两路共用 A 的语音。 |
| host/protocol.py、控制台 | 规程、背景、模板可用 TXT、MD、可提取文字的 PDF 或 DOCX 正文。每份上限 8 MiB，文字最多取前 16000 字。模板只指导写作风格，不复刻版式。扫描件需另做 OCR。备注最多 4000 字。 |
| host/finalize.py、host/review.html | 仅从已确认正文撰写摘要、目的与原理、过程、分析、误差、规程对照、结论，证据不足可缺章。检查事件引用和数字、常见单位是否有出处，不能保证推论正确。手写目的和结论由用户负责。 |
| src/labscribe/console.py、console_page.py | 控制台可保存 reviewed.json，导出 Word、HTML 和打印 PDF。未处理项只进入 partial_report，全部处理并确认至少一条事实后才能形成 final_report。保留疑点另列。服务端保存 JSON 与 HTML，Word 下载到浏览器。 |
| 仪器图表 | CSV 须为 UTF-8，XLSX 取活动工作表。首行标题，其后最多 2000 行，取前两列有限数字，原行顺序绘制折线。HTML、Word 中单列附件，不作为模型已核实的实验结果。 |
| host/assist.py、report/providers.py | 提取、匹配和补帧按请求内容缓存有效结果，失败最多尝试三次。补帧失败保留原记录。model_calls.jsonl 记调用耗时、失败和模型返回的 Token。核对模式统计含重试、后续撰写，不含自检和 ASR。快速模式沿用 scientific.meta.json。 |
| evaluation/evaluate_review.py | 用独立人工答案评估事件精确率、召回率、误报和冲突漏报。避免将时间窗口覆盖率当作识别准确率。 |

## 验证记录

- 安装额外依赖后运行 python -B replay.py，47 项测试通过。复跑对比单机位与模拟双路的 lab_note.json、review.json、report.meta.json。
- 历史 76 帧样例的 8 个短动作窗口，原默认 26 帧覆盖 1 个，新版限制 26 帧覆盖 2 个，自动保留 76 帧覆盖 8 个。三者均为同一已标注样例的二次选帧测试。原始抽帧仍可能漏动作。
- 从原视频截取带 1.24 秒偏移的音轨，交换输入分别测得 +1.24 秒和 -1.24 秒。82.50 秒器材疑点用 FFmpeg 实际提取四张邻帧和两张局部图。模型判断由测试替身提供。
- Chromium 核对流程测试覆盖 JSON 保存、部分报告、模拟 AI 章节、正式报告、仪器图和 DOCX 下载。真实 PDF 文本读取及测试表格解析通过。
- 尚未在 Windows 便携运行时、RDK、真实双摄及拟用的本地视觉模型上完成整体验收。没有独立标注集，暂无语义识别准确率或实际 Token 成本。现有演示不能证明双摄增益。

## 真实评测交接

另拍一组同步视频，在独立素材上分别运行 A、B 和双路。人工在看预测前标注 truth.json。示例为 [{"id":"T1","kind":"operation","start_s":1,"end_s":3,"conflict":false}]。再核对预测的动作、对象、读数和单位，用 assignments.json 记录每个预测对应的真值，例如 {"E001":"T1","E002":null}。重复预测、错误和无匹配标 null。使用相同时间基准。执行 python evaluation/evaluate_review.py lab_note.json truth.json assignments.json。保留每组的模型版本、帧预算、调用记录和人工核对耗时。

## 数据与合并

核对稿含原图和转写。配置、缓存、reviewed.json 及最终文件中可能有实验资料，请限制分享范围。启用外部模型会发送相应画面和转写，点击撰写时会发送确认后的正文、目的与文字参考资料。仪器表只在本地绘图。建议优先使用团队本地服务。

同一基线可在干净分支先运行 git apply --check LabScribe-C-next.patch，确认无冲突后再运行 git apply LabScribe-C-next.patch。ZIP 是完整源码快照，补丁和 ZIP 二选一。历史样例和文档保留，新增说明以本文件为准。
