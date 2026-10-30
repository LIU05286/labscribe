from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..models import ContractError, Utterance


def utterances_from_whisper(payload: dict[str, Any]) -> tuple[Utterance, ...]:
    segments = payload.get("segments")
    if not isinstance(segments, list):
        raise ContractError("Whisper payload must contain a segments array")
    utterances: list[Utterance] = []
    for segment in segments:
        if not isinstance(segment, dict):
            raise ContractError("Whisper segment must be an object")
        text = str(segment.get("text", "")).strip()
        if not text:
            continue
        utterances.append(
            Utterance(
                start_s=float(segment["start"]),
                end_s=float(segment["end"]),
                text=text,
                critical=_is_critical(text),
                source="whisper",
            )
        )
    return tuple(utterances)


def load_utterances(path: str | Path) -> tuple[Utterance, ...]:
    source = Path(path)
    text = source.read_text(encoding="utf-8")
    if source.suffix == ".jsonl":
        payloads = [json.loads(line) for line in text.splitlines() if line.strip()]
        return tuple(Utterance.from_dict(item) for item in payloads)
    payload: Any = json.loads(text)
    if isinstance(payload, dict) and "segments" in payload:
        return utterances_from_whisper(payload)
    if isinstance(payload, dict) and "utterances" in payload:
        payload = payload["utterances"]
    if not isinstance(payload, list):
        raise ContractError("ASR payload must be a segment array or a Whisper JSON object")
    utterances: list[Utterance] = []
    for item in payload:
        if not isinstance(item, dict):
            raise ContractError("ASR item must be an object")
        data = dict(item)
        if "start_s" not in data and "start" in data:
            data["start_s"] = data["start"]
        if "end_s" not in data and "end" in data:
            data["end_s"] = data["end"]
        utterances.append(Utterance.from_dict(data))
    return tuple(utterances)


def _is_critical(text: str) -> bool:
    upper = text.upper()
    return "[CRITICAL_NOTE]" in upper or "记录关键" in text or "记一下读数" in text

