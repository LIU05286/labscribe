"""Select evidence from a video and build the LabScribe timeline."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from statistics import median

from labscribe.audio import load_utterances
from labscribe.capture.sampler import normalized_frame_difference
from labscribe.models import ExperimentMeta, FrameRecord, Timeline
from labscribe.runtime import configure_runtime

from .report_video import build_report

FPS = 4
WIDTH, HEIGHT = 128, 80
GRID = f"fps={FPS}:start_time=0:round=near"


def ffmpeg(*args: str) -> list[str]:
    return ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *args]


def sharpness(frame: bytes) -> float:
    total = squares = 0
    for y in range(1, HEIGHT - 1):
        for x in range(1, WIDTH - 1):
            i = y * WIDTH + x
            value = (4 * frame[i] - frame[i-1] - frame[i+1]
                     - frame[i-WIDTH] - frame[i+WIDTH])
            total += value
            squares += value * value
    n = (WIDTH - 2) * (HEIGHT - 2)
    return max(0.0, squares / n - (total / n) ** 2)


def scan(video: Path) -> list[tuple[float, float]]:
    scores = []
    previous = None
    command = ffmpeg(
        "-i", str(video), "-map", "0:v:0", "-vf",
        f"{GRID},scale={WIDTH}:{HEIGHT}:flags=area,format=gray",
        "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
    )
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        assert process.stdout is not None
        while frame := process.stdout.read(WIDTH * HEIGHT):
            if len(frame) != WIDTH * HEIGHT:
                raise RuntimeError("incomplete sampled image")
            motion = normalized_frame_difference(previous, frame) if previous else 0.0
            scores.append((motion, sharpness(frame)))
            previous = frame
        if process.wait() or not scores:
            raise RuntimeError("unable to decode any video frames")
    return scores


def select_frames(
    scores: list[tuple[float, float]], budget: int, anchors: list[float]
) -> dict[int, str]:
    if budget < 3:
        raise ValueError("--max-frames must be at least 3")
    last = len(scores) - 1
    chosen = {0: "start", last: "end"}
    for seconds in anchors:
        if not math.isfinite(seconds) or not 0 <= seconds <= last / FPS + 1 / FPS:
            raise ValueError(f"anchor outside video: {seconds}")
        chosen[max(0, min(last, round(seconds * FPS)))] = "anchor"
    if len(chosen) > budget:
        raise ValueError("--max-frames must cover all distinct anchors plus video boundaries")

    threshold = max(0.025, median(m for m, _ in scores) * 1.5)
    quality_scale = max(1.0, median(s for _, s in scores))
    remaining = min(budget - len(chosen), last - 1)
    for bucket in range(max(0, remaining)):
        left = 1 + (last - 1) * bucket // remaining
        right = 1 + (last - 1) * (bucket + 1) // remaining
        candidates = [i for i in range(left, right) if i not in chosen]
        if not candidates:
            continue

        def rank(i: int) -> float:
            motion, quality = scores[i]
            return math.log1p(quality / quality_scale) + 0.65 * min(motion / threshold, 2.5)

        best = max(candidates, key=rank)
        chosen[best] = "motion" if scores[best][0] >= threshold else "coverage"
    return dict(sorted(chosen.items()))


def run(args: argparse.Namespace) -> None:
    video = Path(args.video).resolve(strict=True)
    out = Path(args.out).resolve()
    frames = out / "frames"
    frames.mkdir(parents=True, exist_ok=False)
    meta = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)
    ]))
    audio_present = any(s["codec_type"] == "audio" for s in meta["streams"])
    if audio_present:
        subprocess.run(ffmpeg(
            "-i", str(video), "-map", "0:a:0", "-af", "aresample=async=1:first_pts=0",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out / "audio.wav")
        ), check=True)

    if args.asr:
        utterances = load_utterances(args.asr)
    elif args.whisper_model and audio_present:
        stem = out / "whisper_raw"
        subprocess.run([
            args.whisper_cli, "-m", args.whisper_model, "-f", str(out / "audio.wav"),
            "-l", args.language, "-oj", "-of", str(stem), "-ng",
        ], check=True)
        payload = json.loads(stem.with_suffix(".json").read_text(encoding="utf-8"))
        normalized = out / "asr.json"
        normalized.write_text(json.dumps({"segments": [
            {"start": s["offsets"]["from"] / 1000, "end": s["offsets"]["to"] / 1000,
             "text": s["text"].strip()} for s in payload["transcription"]
        ]}, ensure_ascii=False, indent=2), encoding="utf-8")
        utterances = load_utterances(normalized)
    else:
        utterances = ()

    scores = scan(video)
    selected = select_frames(scores, args.max_frames, args.anchor)
    expression = "+".join(f"eq(n\\,{idx})" for idx in selected)
    subprocess.run(ffmpeg(
        "-i", str(video), "-map", "0:v:0", "-vf", f"{GRID},select={expression}",
        "-fps_mode", "vfr", "-q:v", "2", str(frames / "F%03d.jpg")
    ), check=True)
    paths = sorted(frames.glob("F*.jpg"))
    if len(paths) != len(selected):
        raise RuntimeError("exported frame count differs from the selected count")
    timeline = Timeline(
        ExperimentMeta(video.stem, args.title or video.stem),
        tuple(FrameRecord(
            timestamp_s=idx / FPS,
            path=path.relative_to(out).as_posix(),
            sharpness=scores[idx][1],
            motion=scores[idx][0],
            critical=reason == "anchor",
            rois=(),
            capture_reason=reason,
        ) for (idx, reason), path in zip(selected.items(), paths, strict=True)),
        tuple(sorted(utterances, key=lambda u: u.start_s)),
    )
    (out / "timeline.json").write_text(
        json.dumps(timeline.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "video.meta.json").write_text(json.dumps({
        "source": video.name, "duration_s": float(meta["format"]["duration"]),
        "sample_fps": FPS, "candidate_frames": len(scores), "selected_frames": len(paths),
        "audio_track": audio_present, "speech_segments": len(utterances),
        "whisper_model": Path(args.whisper_model).name if args.whisper_model else None,
        "transcription_status": "supplied" if args.asr else
        ("transcribed" if args.whisper_model and audio_present else
         ("audio_extracted" if audio_present else "no_audio")),
    }, indent=2) + "\n", encoding="utf-8")
    print(out / "timeline.json")
    if args.observations or args.report_model:
        build_report(out, observations=args.observations, model=args.report_model,
                     base_url=args.base_url, reference=args.reference)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video")
    parser.add_argument("--out", required=True, help="new run directory")
    parser.add_argument("--title")
    parser.add_argument("--max-frames", type=int, default=32)
    parser.add_argument("--anchor", action="append", type=float, default=[])
    speech = parser.add_mutually_exclusive_group()
    speech.add_argument("--asr", help="existing LabScribe or Whisper transcript JSON")
    speech.add_argument("--whisper-model", help="local multilingual whisper.cpp model")
    parser.add_argument("--whisper-cli", default="whisper-cli")
    parser.add_argument("--language", default="zh", help="Whisper language code or auto")
    report = parser.add_mutually_exclusive_group()
    report.add_argument("--observations", type=Path, help="reviewed observations JSON")
    report.add_argument("--report-model", help="vision-capable OpenAI-compatible model")
    parser.add_argument("--base-url")
    parser.add_argument("--reference", type=Path, help="optional reference text for model")
    args = parser.parse_args()
    configure_runtime()
    try:
        run(args)
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
