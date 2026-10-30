from __future__ import annotations

import argparse
import time
from pathlib import Path

from labscribe.capture.triggers import write_trigger_marker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Write a critical marker from a GPIO button")
    parser.add_argument(
        "--pin",
        type=int,
        default=17,
        help="platform GPIO pin using 3.3V logic; verify numbering on RDK S100",
    )
    parser.add_argument("--trigger-dir", default="runtime/triggers")
    parser.add_argument("--bounce-time", type=float, default=0.08)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        from gpiozero import Button
    except ImportError as exc:
        raise SystemExit('gpiozero is required: pip install gpiozero') from exc
    trigger_dir = Path(args.trigger_dir)
    button = Button(args.pin, pull_up=True, bounce_time=args.bounce_time)

    def on_press() -> None:
        marker = write_trigger_marker(trigger_dir, source=f"gpio_{args.pin}")
        print(f"critical marker: {marker}", flush=True)

    button.when_pressed = on_press
    print(f"listening on GPIO {args.pin}; press Ctrl+C to stop")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        button.close()


if __name__ == "__main__":
    raise SystemExit(main())

