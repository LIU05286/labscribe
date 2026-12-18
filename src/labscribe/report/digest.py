"""把一次采集压成"纯文本模型也能读"的事件摘要。

上游如果只接纯文本模型（如 DeepSeek 官方 chat 接口），拿不到像素内容，
报告就只能建立在结构化证据上：什么时候在动、动多久、抓到多少帧、有没有人工标记。
这里负责把 timeline 里的这些信息整理成一段紧凑的文本，明确写清"没有图像理解"，
避免模型凭空描述读数或颜色。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..models import FrameRecord, Timeline
from .prompt import format_seconds

MOTION_REASONS = {"motion", "motion_interrupt", "manual_trigger"}
BURST_GAP_S = 1.5


@dataclass(frozen=True)
class MotionEvent:
    start_s: float
    end_s: float
    frames: int
    peak_motion: float
    critical: bool = False
    cameras: tuple[str, ...] = ()

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def motion_events(timeline: Timeline, *, gap_s: float = BURST_GAP_S) -> tuple[MotionEvent, ...]:
    """把动作期的关键帧按时间间隔聚成若干段事件。

    双机位会让同一时刻出现多条帧记录，这里先按时间戳合并（motion 取各机位最大值），
    所以 ``frames`` 是"有几个采样时刻"，``cameras`` 记录这些时刻涉及的机位。
    """
    grouped: dict[float, tuple[float, bool, set[str]]] = {}
    for frame in timeline.frames:
        if frame.capture_reason not in MOTION_REASONS and not frame.critical:
            continue
        key = round(frame.timestamp_s, 3)
        motion, critical, cameras = grouped.get(key, (0.0, False, set()))
        grouped[key] = (
            max(motion, frame.motion),
            critical or frame.critical,
            cameras | {frame.camera},
        )
    events: list[MotionEvent] = []
    current: list[float] = []
    for timestamp in sorted(grouped):
        if current and timestamp - current[-1] > gap_s:
            events.append(_to_event(current, grouped))
            current = []
        current.append(timestamp)
    if current:
        events.append(_to_event(current, grouped))
    return tuple(events)


def _to_event(timestamps: list[float], grouped: dict[float, tuple[float, bool, set[str]]]) -> MotionEvent:
    return MotionEvent(
        start_s=timestamps[0],
        end_s=timestamps[-1],
        frames=len(timestamps),
        peak_motion=max(grouped[t][0] for t in timestamps),
        critical=any(grouped[t][1] for t in timestamps),
        cameras=tuple(sorted({cam for t in timestamps for cam in grouped[t][2]})),
    )


def render_session_digest(timeline: Timeline) -> str:
    events = motion_events(timeline)
    frames = timeline.frames
    duration = max((frame.timestamp_s for frame in frames), default=0.0)
    motion_frames = sum(1 for frame in frames if frame.capture_reason in MOTION_REASONS)
    critical_frames = sum(1 for frame in frames if frame.critical)
    camera_names = sorted({frame.camera for frame in frames})
    lines = [
        "【本次采集的结构化摘要（无图像语义理解）】",
        f"机位：{'、'.join(camera_names) or 'main'}（{len(camera_names)} 路）。",
        f"采集时长：约 {duration:.1f} 秒；关键帧 {len(frames)} 张，其中动作触发 "
        f"{motion_frames} 张、人工标记 {critical_frames} 张。",
        "判据：平缓期每 3 秒 1 张；画面变化像素占比超过阈值即升频到每秒 4 张。",
        f"识别到 {len(events)} 段画面明显变化：",
    ]
    if not events:
        lines.append("  （未出现超过阈值的变化，全程按平缓期节奏采集）")
    for index, event in enumerate(events, start=1):
        critical = "，含人工标记" if event.critical else ""
        lines.append(
            f"  {index}. {format_seconds(event.start_s)}–{format_seconds(event.end_s)}"
            f"（持续 {event.duration_s:.1f}s，峰值变化 {event.peak_motion * 100:.1f}% 像素，"
            f"关键帧 {event.frames} 张{critical}）"
        )
    if timeline.utterances:
        lines.append(f"语音片段：{len(timeline.utterances)} 条（已按时间窗对齐到关键帧）。")
    else:
        lines.append("语音片段：本次没有录音输入。")
    lines.extend(
        [
            "",
            "重要约束：本次上游模型没有收到任何图像内容，也没有视觉理解能力。",
            "因此报告只能描述'何时出现明显动作、持续多久、抓到多少帧'这类结构化事实；",
            "任何具体的仪器读数、颜色变化、试剂体积，一律写成 [待确认] 并注明需要人工看图核对。",
        ]
    )
    return "\n".join(lines)
