"""Optional context, never an evidence ID."""
from pathlib import Path


def context(path: Path | None) -> dict:
    if path is None:
        return {}
    return {"reference_context": path.read_text(encoding="utf-8")}
