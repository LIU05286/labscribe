from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def read_urls(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def download(url: str, output_dir: Path) -> tuple[bool, str]:
    command = [
        "yt-dlp",
        "--no-playlist",
        "--write-info-json",
        "--output",
        str(output_dir / "%(id)s.%(ext)s"),
        url,
    ]
    completed = subprocess.run(command, check=False)
    return completed.returncode == 0, "downloaded" if completed.returncode == 0 else "failed"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build an authorized experiment video manifest")
    parser.add_argument("--urls", required=True, help="text file with one URL per line")
    parser.add_argument("--out", required=True, help="download and manifest directory")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    output_dir = Path(args.out)
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for index, url in enumerate(read_urls(Path(args.urls)), start=1):
        if args.download:
            ok, status = download(url, output_dir)
        else:
            ok, status = True, "pending"
        entries.append(
            {
                "sample_id": f"sample-{index:03d}",
                "url": url,
                "status": status,
                "usable": ok,
            }
        )
    manifest = output_dir / "manifest.json"
    manifest.write_text(
        json.dumps({"samples": entries}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

