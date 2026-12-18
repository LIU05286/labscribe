"""Runtime compatibility helpers (RDK S100 board ships Python 3.10)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

try:  # Python 3.11+
    from datetime import UTC
except ImportError:  # pragma: no cover - Python 3.10
    UTC = timezone.utc

__all__ = ["UTC", "datetime", "timedelta", "timezone"]
