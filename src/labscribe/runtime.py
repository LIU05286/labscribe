from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def user_data_dir() -> Path:
    """Return the writable, movable data directory used by the desktop app."""
    configured = os.environ.get("LABSCRIBE_DATA_DIR", "").strip()
    return Path(configured).expanduser().resolve() if configured else ROOT / "userdata"


def configure_runtime() -> None:
    """Locate bundled Windows tools without changing the user's global configuration."""
    tool_directories = (
        ROOT / "vendor" / "ffmpeg" / "bin",
        ROOT / "vendor" / "openssh",
    )
    path_parts = [str(path) for path in tool_directories if path.is_dir()]
    if path_parts:
        os.environ["PATH"] = os.pathsep.join(path_parts + [os.environ.get("PATH", "")])
    cache = user_data_dir() / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("LABSCRIBE_SSH_KNOWN_HOSTS", str(user_data_dir() / "known_hosts"))
    os.environ.setdefault("XDG_CACHE_HOME", str(cache))
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def python_executable() -> Path:
    """Use the console Python for child jobs, never re-launch the GUI executable."""
    if os.name == "nt":
        candidate = ROOT / "python.exe"
        if candidate.is_file():
            return candidate
    return Path(sys.executable)


def resolve_project_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def portable_path(value: str | Path) -> str:
    """Store project-owned inputs relatively so a moved app can resume sessions."""
    if not str(value):
        return ""
    path = Path(value)
    if not path.is_absolute():
        return path.as_posix()
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except (OSError, ValueError):
        return str(path)
