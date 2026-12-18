from __future__ import annotations

import re
from collections.abc import Iterable

from ..audio.align import TimelineBlock, align_timeline
from ..models import Timeline, Utterance
from .digest import motion_events
from .prompt import format_seconds


def _unique_utterances(utterances: Iterable[Utterance]) -> tuple[Utterance, ...]:
    seen: set[tuple[float, float, str]] = set()
    result: list[Utterance] = []
    for utterance in utterances:
        key = (utterance.start_s, utterance.end_s, utterance.text)
        if key not in seen:
            seen.add(key)
            result.append(utterance)
    return tuple(result)


def _likely_measurement(text: str) -> bool:
    return bool(
        re.search(
            r"(?:\d+(?:\.\d+)?|[零一二三四五六七八九十百千万点两]+)\s*"
            r"(?:ml|mL|L|g|mg|kg|s|min|h|°C|℃|毫米|毫升|克|秒|分钟|度)",
            text,
        )
    )


def _render_timeline(blocks: tuple[TimelineBlock, ...]) -> list[str]:
    if not blocks:
        return ["- 未观察到可用证据。"]
    lines: list[str] = []
    for block in blocks:
        marker = "**[关键]** " if block.critical else ""
        if block.frame is None:
            lines.append(f"- {marker}`{format_seconds(block.timestamp_s)}` 无对应图像。")
        else:
            lines.append(
                f"- {marker}`{format_seconds(block.timestamp_s)}` "
                f"图像 `{block.frame.path}`，原因 `{block.frame.capture_reason}`。"
            )
        for utterance in block.utterances:
            voice_marker = "**[关键语音]** " if utterance.critical else ""
            lines.append(
                f"  - {voice_marker}语音 "
                f"`{format_seconds(utterance.start_s)}-{format_seconds(utterance.end_s)}`："
                f"{utterance.text}"
            )
    return lines


def _render_events(timeline: Timeline) -> list[str]:
    events = motion_events(timeline)
    if not events:
        return ["- 全程未出现超过阈值的画面变化，按平缓期节奏采集。"]
    lines: list[str] = []
    for index, event in enumerate(events, start=1):
        marker = "**[含人工标记]** " if event.critical else ""
        lines.append(
            f"- {marker}`{format_seconds(event.start_s)}-{format_seconds(event.end_s)}` "
            f"持续 {event.duration_s:.1f}s，峰值变化 {event.peak_motion * 100:.1f}% 像素，"
            f"关键帧 {event.frames} 张。"
        )
    return lines


def render_fallback_report(timeline: Timeline) -> str:
    blocks = align_timeline(timeline)
    utterances = _unique_utterances(
        utterance for block in blocks for utterance in block.utterances
    )
    critical_blocks = [block for block in blocks if block.critical]
    measurements = [utterance for utterance in utterances if _likely_measurement(utterance.text)]
    lines = [
        "# 实验记录（离线模板）",
        "",
        "## 实验概要",
        f"- 实验标题：{timeline.meta.title}",
        f"- 实验 ID：{timeline.meta.experiment_id}",
        f"- 开始时间：{timeline.meta.started_at or '未提供'}",
        f"- 操作者：{timeline.meta.operator or '未提供'}",
        f"- 证据规模：{len(timeline.frames)} 个关键帧，{len(timeline.utterances)} 条语音片段。",
        "",
        "## 实验时间线",
        *_render_timeline(blocks),
        "",
        "## 动作事件（自适应抽帧）",
        *_render_events(timeline),
        "",
        "## 关键现象",
    ]
    if critical_blocks:
        for block in critical_blocks:
            lines.append(f"- `{format_seconds(block.timestamp_s)}` 人工高优标记。")
            if block.frame is not None:
                lines.append(f"  - 证据图：`{block.frame.path}`")
            for utterance in block.utterances:
                if utterance.critical:
                    lines.append(f"  - 关键语音：{utterance.text}")
    else:
        lines.append("- 未观察到人工标记的关键事件。")
    lines.extend(["", "## 数据与读数"])
    if measurements:
        for utterance in measurements:
            lines.append(
                f"- `{format_seconds(utterance.start_s)}` {utterance.text} "
                "（需对照同时段 ROI 或仪器画面核验）"
            )
    else:
        lines.append("- 未从语音转写中识别到带单位的数值，待人工确认。")
    lines.extend(
        [
            "",
            "## 异常与风险",
            "- 本报告为离线模板生成，未进行视觉大模型语义判断。",
            "- 模糊帧、网络中断和 ASR 错误仍需通过采集日志检查。",
            "",
            "## 待人工确认",
            "- 请核对所有读数、单位与对应时间戳。",
            "- 请检查关键事件前后的全景图与 ROI 切片。",
            "- 视觉模型未接入时，颜色变化和仪器状态均未自动判别。",
            "",
        ]
    )
    return "\n".join(lines)

