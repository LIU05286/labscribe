from labscribe.report.prompt import format_seconds
from .observation_extractor import LABELS


def index_links(evidence: dict, keys: list[str]) -> str:
    return "、".join(f"[{key}]({evidence[key]['path']})" if evidence[key]["type"] == "image"
                    else f"[{key}](transcript.md#{key.lower()})" for key in keys)


def markdown(root, timeline, evidence, note, review):
    lines = [f"# {timeline.meta.title}", "", "实验记录草稿，待人工核验。", "",
             f"资料包含 {len(timeline.frames)} 张关键帧和 {len(timeline.utterances)} 条语音转写。",
             "", "## 实验过程与观察", ""]
    for item in note:
        time = format_seconds(item["start_s"])
        refs = index_links(evidence, item["evidence"])
        value = f"（{item['number']} {item['unit']}）" if item["kind"] == "measurement" else ""
        lines.append(f"- **{time} · {LABELS[item['kind']]}** {item['text']}{value}。 证据 {refs}。")
        if item["review"]:
            lines.append(f"  **【待确认】** {item['review']}")
    if not note:
        lines.append("没有足够证据整理实际步骤。")
    if not any(item["kind"] == "measurement" for item in note):
        lines += ["", "## 数据与读数", "", "当前证据未支持可记录的定量结果。"]
    lines += ["", "## 待确认", ""]
    for item in review:
        lines.append(f"- {item['question']} 证据 {index_links(evidence, item['evidence'])}。")
    if not review:
        lines.append("- 请逐条复核关键观察和证据。")
    lines += ["", "[完整语音转写](transcript.md) · [证据索引](evidence_index.json)"]
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(root / "report.md")


