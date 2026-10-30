from __future__ import annotations

from .models import ExperimentMeta, FrameRecord, Timeline, Utterance


def demo_timeline() -> Timeline:
    return Timeline(
        meta=ExperimentMeta(
            experiment_id="demo-2026-001",
            title="酸碱指示剂滴定演示",
            started_at="2026-10-30T09:30:00+08:00",
            operator="demo",
        ),
        frames=(
            FrameRecord(
                timestamp_s=8.0,
                path="frames/frame_0008.000s.jpg",
                sharpness=142.3,
                motion=0.01,
                rois=("frames/frame_0008.000s__balance_display.jpg",),
            ),
            FrameRecord(
                timestamp_s=28.5,
                path="frames/frame_0028.500s.jpg",
                sharpness=136.8,
                motion=0.17,
                rois=("frames/frame_0028.500s__beaker.jpg",),
                capture_reason="motion",
            ),
            FrameRecord(
                timestamp_s=43.0,
                path="frames/frame_0043.000s.jpg",
                sharpness=151.0,
                motion=0.22,
                critical=True,
                rois=(
                    "frames/frame_0043.000s__beaker.jpg",
                    "frames/frame_0043.000s__balance_display.jpg",
                ),
                capture_reason="manual_trigger",
            ),
        ),
        utterances=(
            Utterance(6.0, 10.0, "确认天平归零，准备加入五克样品。"),
            Utterance(27.0, 31.0, "样品已经加入，溶液开始由无色变为浅蓝色。"),
            Utterance(
                41.0,
                45.5,
                "记录关键现象，当前读数为十二点四毫升，溶液明显变蓝。",
                critical=True,
            ),
        ),
    )

