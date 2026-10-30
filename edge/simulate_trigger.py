from __future__ import annotations

import argparse

from labscribe.capture.triggers import write_trigger_marker


def main() -> int:
    parser = argparse.ArgumentParser(description="Write a simulated critical trigger")
    parser.add_argument("--trigger-dir", default="runtime/triggers")
    parser.add_argument("--source", default="simulated_foot_switch")
    parser.add_argument("--note", default="manual demo trigger")
    args = parser.parse_args()
    marker = write_trigger_marker(
        args.trigger_dir,
        source=args.source,
        note=args.note,
    )
    print(marker)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

