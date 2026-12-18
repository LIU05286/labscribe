from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from labscribe.audio import load_utterances


def extract_audio(media: str | Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(media),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(target),
    ]
    subprocess.run(command, check=True)


def run_whisper(audio: Path, output_dir: Path, model: str, language: str) -> Path:
    model_dir = os.environ.get("LABSCRIBE_WHISPER_MODEL_DIR")
    if not model_dir:
        model_dir = str(Path(__file__).resolve().parents[1] / "data" / "models" / "whisper")
    command = [
        sys.executable,
        "-m",
        "whisper",
        str(audio),
        "--model",
        model,
        "--model_dir",
        model_dir,
        "--language",
        language,
        "--output_format",
        "json",
        "--output_dir",
        str(output_dir),
    ]
    subprocess.run(command, check=True)
    return output_dir / f"{audio.stem}.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract audio and transcribe it with Whisper")
    parser.add_argument("--media", required=True, help="video or audio file")
    parser.add_argument("--out", required=True, help="output directory")
    parser.add_argument("--model", default="small")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--skip-asr", action="store_true")
    args = parser.parse_args()
    output_dir = Path(args.out)
    audio_path = output_dir / "audio.wav"
    extract_audio(args.media, audio_path)
    if args.skip_asr:
        print(audio_path)
        return 0
    whisper_json = run_whisper(audio_path, output_dir, args.model, args.language)
    utterances = load_utterances(whisper_json)
    output_path = output_dir / "asr.json"
    output_path.write_text(
        json.dumps(
            {"utterances": [utterance.to_dict() for utterance in utterances]},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

