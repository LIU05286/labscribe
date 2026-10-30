from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TriggerMarker:
    source: str
    created_at: str
    note: str = ""


def write_trigger_marker(
    directory: str | Path,
    *,
    source: str = "foot_switch",
    note: str = "",
    now: datetime | None = None,
) -> Path:
    target_dir = Path(directory)
    target_dir.mkdir(parents=True, exist_ok=True)
    created = now or datetime.now(UTC)
    payload = {
        "source": source,
        "created_at": created.isoformat(),
        "note": note,
    }
    final_path = target_dir / f"trigger_{created.timestamp():.6f}.json"
    temp_path = final_path.with_suffix(".tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(temp_path, final_path)
    return final_path


def pop_trigger_markers(directory: str | Path) -> tuple[TriggerMarker, ...]:
    target_dir = Path(directory)
    if not target_dir.is_dir():
        return ()
    markers: list[TriggerMarker] = []
    for path in sorted(target_dir.glob("trigger_*.json")):
        try:
            payload: Any = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                continue
            markers.append(
                TriggerMarker(
                    source=str(payload.get("source", "unknown")),
                    created_at=str(payload.get("created_at", "")),
                    note=str(payload.get("note", "")),
                )
            )
        except (OSError, json.JSONDecodeError):
            continue
        finally:
            path.unlink(missing_ok=True)
    return tuple(markers)

