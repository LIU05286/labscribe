"""Embed only cited media. The review and final export work without a server."""
import hashlib
import json
from pathlib import Path

from labscribe.report import load_image_data_url
from .observation_extractor import LABELS


def render(out, meta, info, events, indexes, roots):
    sources = {}
    for event in events:
        for ref in event["evidence"]:
            if ref in sources:
                continue
            cam, key = ref.split(":")
            row = indexes[cam][key].copy()
            if row["type"] == "image":
                row["src"] = load_image_data_url(roots[cam] / row["path"])
                if not row["src"].startswith(("data:image/jpeg;", "data:image/png;", "data:image/webp;")):
                    raise ValueError("unsupported review image format")
            sources[ref] = row
    data = dict(meta=meta, info=info, events=events, sources=sources, labels=LABELS)
    data["id"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    (out/"draft.id").write_text(data["id"],encoding="utf-8")
    template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    (out / "draft_report.html").write_text(template.replace("__DATA__", payload), encoding="utf-8")
