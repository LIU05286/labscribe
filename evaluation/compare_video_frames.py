"""Compare frame budgets and single-video staggered passes against marked windows."""
import argparse
import json
import math
from pathlib import Path
from random import Random
from statistics import mean

from host.process_video import FPS, scan, select_frames


def stagger(last: int, seed: int) -> tuple[list[int], list[int]]:
    if last < 31:
        raise ValueError("staggered comparison requires at least 32 candidates")
    rng = Random(seed)
    a, b = [0], []
    for bucket in range(30):
        left = 1 + (last - 1) * bucket // 30
        right = 1 + (last - 1) * (bucket + 1) // 30
        jitter = (right - left) // 4
        center = (left + right - 1) // 2
        (a if bucket % 2 == 0 else b).append(
            rng.randint(max(left, center - jitter), min(right - 1, center + jitter))
        )
    b.append(last)
    assert len(a) == len(b) == 16 and not set(a).intersection(b)
    return a, b


def assess(indices, windows):
    times = [idx / FPS for idx in sorted(indices)]
    rows = []
    for event in windows:
        start, end = event["start_s"], event["end_s"]
        times_inside = [t for t in times if start <= t <= end]
        rows.append({**event, "hits_s": times_inside})
    return {
        "frames": len(times), "hit_windows": sum(bool(row["hits_s"]) for row in rows),
        "max_gap_s": max(b - a for a, b in zip(times, times[1:])), "timestamps_s": times,
        "windows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("windows", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    windows = json.loads(args.windows.read_text(encoding="utf-8"))
    scores = scan(args.video)
    last = len(scores) - 1
    if not windows or any(
        not all(math.isfinite(row[k]) for k in ("start_s", "end_s"))
        or not 0 <= row["start_s"] <= row["end_s"] <= last / FPS for row in windows
    ):
        raise ValueError("expected nonempty finite windows within the video")
    result = {}
    for n in (16, 24, 32, 48, 64):
        result[f"adaptive_{n}"] = assess(select_frames(scores, n, []), windows)
        result[f"uniform_{n}"] = assess([round(i * last / (n - 1)) for i in range(n)], windows)
    seed = 42
    a, b = stagger(last, seed)
    result["pass_a"] = assess(a, windows)
    result["pass_b"] = assess(b, windows)
    result["staggered_32"] = assess(a + b, windows)
    trial_hits = [assess(sum(stagger(last, s), []), windows)["hit_windows"] for s in range(20)]
    args.out.write_text(json.dumps({
        "candidate_fps": FPS, "example_seed": seed, "window_count": len(windows),
        "methods": result, "jitter_trials_seeds_0_to_19": trial_hits,
        "jitter_mean": mean(trial_hits),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
