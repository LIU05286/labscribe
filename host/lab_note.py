from __future__ import annotations

import json
from pathlib import Path

from labscribe.audio import align_timeline
from labscribe.models import Timeline
from labscribe.report.prompt import format_seconds


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def evidence_index(timeline: Timeline, root: Path) -> dict:
    result = {}
    for i, frame in enumerate(timeline.frames, 1):
        key = f"F{i:03d}"
        for suffix, path in [("", frame.path), *(
            (f"R{j}", path) for j, path in enumerate(frame.rois, 1)
        )]:
            source = (root / path).resolve()
            if not source.is_relative_to(root) or not source.is_file():
                raise ValueError(f"image path missing or outside run directory: {path}")
            result[key + suffix] = {
                "type": "image", "start_s": frame.timestamp_s,
                "path": source.relative_to(root).as_posix(),
                "parent": key if suffix else None,
            }
    for i, speech in enumerate(timeline.utterances, 1):
        result[f"U{i:03d}"] = {
            "type": "speech", "start_s": speech.start_s, "end_s": speech.end_s,
            "text": speech.text,
        }
    return result


def prepare(root: Path):
    timeline = Timeline.from_dict(json.loads((root / "timeline.json").read_text(encoding="utf-8")))
    evidence = evidence_index(timeline, root)
    write_json(root / "evidence_index.json", evidence)
    transcript = ["# 带时间戳的语音原始转写", "", "专有名词及读数请对照音频核验。", ""]
    for key, row in evidence.items():
        if row["type"] == "speech":
            start = format_seconds(row["start_s"])
            end = format_seconds(row["end_s"])
            transcript += [f'<a id="{key.lower()}"></a>', f"**{key}　{start}–{end}**", "", row["text"], ""]
    (root / "transcript.md").write_text("\n".join(transcript), encoding="utf-8")
    frame_ids = {row["path"]: key for key, row in evidence.items()
                 if row["type"] == "image" and row["parent"] is None}
    speech_ids = {u: f"U{i:03d}" for i, u in enumerate(timeline.utterances, 1)}
    write_json(root / "aligned.json", [
        {"time_s": block.timestamp_s, "frame": frame_ids[block.frame.path] if block.frame else None,
         "speech": [speech_ids[u] for u in block.utterances]}
        for block in align_timeline(timeline, 1.0)
    ])

    return timeline, evidence


def save_note(root, meta, events, info):
    write_json(root / "lab_note.json", {"experiment": meta, "events": events})
    write_json(root / "review.json", [
        {"event": item["id"], "question": item["review"], "status": "pending",
         "evidence": item["evidence"]} for item in events if item["review"]
    ])
    write_json(root / "report.meta.json", {
        **info, "status": "draft", "human_review": "pending",
        "validated_reference_count": sum(len(item["evidence"]) for item in events)
    })
