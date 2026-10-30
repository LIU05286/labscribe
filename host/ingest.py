from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from labscribe.audio import load_utterances
from labscribe.models import Timeline


def load_frames(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    payload: Any = json.loads(text)
    if not isinstance(payload, list):
        raise ValueError("frame manifest must be JSONL or a JSON array")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge edge frames and ASR into a timeline")
    parser.add_argument("--frames", required=True, help="frames.jsonl or frames.json")
    parser.add_argument("--asr", help="normalized ASR JSON or Whisper JSON")
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--started-at", default="")
    parser.add_argument("--operator", default="")
    parser.add_argument("--audio-offset", type=float, default=0.0)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    frames = load_frames(Path(args.frames))
    utterances = [] if not args.asr else list(load_utterances(args.asr))
    if args.audio_offset:
        utterances = [
            replace(
                utterance,
                start_s=max(0.0, utterance.start_s + args.audio_offset),
                end_s=max(0.0, utterance.end_s + args.audio_offset),
            )
            for utterance in utterances
        ]
    payload = {
        "meta": {
            "experiment_id": args.experiment_id,
            "title": args.title,
            "started_at": args.started_at,
            "operator": args.operator,
        },
        "frames": frames,
        "utterances": [utterance.to_dict() for utterance in utterances],
    }
    timeline = Timeline.from_dict(payload)
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(timeline.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

