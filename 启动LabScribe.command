#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PYTHONPATH=src:.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
py="${LABSCRIBE_PYTHON:-$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python}"
[[ -x "$py" ]] || py=python3
args=()
video=Videos2026-11-23_145600_469.mp4
for f in "$video" "../$video"; do
  if [[ -f "$f" ]] && command -v ffmpeg >/dev/null; then args=(--video "$f"); break; fi
done
"$py" -B -m labscribe.desktop &
main=$!
trap 'kill "$main" 2>/dev/null || true' EXIT
"$py" -B review_demo.py "${args[@]}"
