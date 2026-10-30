from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.metrics import compare_sampling
from labscribe.models import Timeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare fixed and adaptive visual token costs")
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--duration", type=float, required=True)
    parser.add_argument("--fixed-interval", type=float, default=1.0)
    parser.add_argument("--tokens-per-frame", type=int, default=512)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    timeline = Timeline.from_dict(json.loads(Path(args.timeline).read_text(encoding="utf-8")))
    comparison = compare_sampling(
        timeline,
        duration_s=args.duration,
        fixed_interval_s=args.fixed_interval,
        tokens_per_frame=args.tokens_per_frame,
    )
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(comparison.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(comparison.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

