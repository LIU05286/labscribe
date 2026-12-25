"""Generate a self-contained, reviewable report from one or two aligned runs."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

from labscribe.report import OpenAICompatibleProvider
from .confidence import score, diagnostics, quality, strength
from .assist import Meter, recheck
from .evidence_fusion import fuse
from .lab_note import prepare, save_note, write_json
from .markdown_report import markdown
from .observation_extractor import extract, validate_observations
from .protocol import context
from .review_html import render


def build_report(root: Path, *, observations=None, model=None, base_url=None, reference=None,
                 camera_b=None, observations_b=None, offset_b=0.0, tolerance=2.0,
                 output=None, simulation=False, batch_size=6, extra_payload=None, api_key=None,
                 videos=None, recheck_limit=0, materials=None, legacy=False):
    root = root.resolve()
    if not math.isfinite(offset_b) or not math.isfinite(tolerance) or tolerance < 0 or batch_size < 1:
        raise ValueError("invalid offset, tolerance or batch size")
    if bool(observations_b) != bool(observations and camera_b) or (simulation and not camera_b):
        raise ValueError("provide one observations file per camera, or use --model")
    if camera_b and root == camera_b.resolve():
        raise ValueError("camera B requires a separate run")
    out = output or (root / "dual-report" if camera_b else root)
    out.mkdir(parents=True, exist_ok=True)
    provider = None
    if not observations or (model and videos and recheck_limit):
        if not model or not base_url:
            raise ValueError("pass an observations file or both --model and --base-url")
        provider = OpenAICompatibleProvider(base_url=base_url, model=model,
                                            api_key=api_key or os.environ.get("LABSCRIBE_API_KEY") or "local",
                                            extra_payload=extra_payload)
        provider = Meter(provider, out, [model,base_url,extra_payload])
    roots = {"A": root}
    if camera_b:
        roots["B"] = camera_b.resolve()
    indexes, groups = {}, {}
    for cam, path in roots.items():
        timeline, evidence = prepare(path)
        if cam == "A":
            primary = timeline
        indexes[cam] = evidence
        source = observations if cam == "A" else observations_b
        rows = (validate_observations(json.loads(source.read_text(encoding="utf-8")), evidence)
                if source else extract(path, evidence, provider, context(reference), batch_size))
        if not legacy:
            for pic in evidence.values():
                if pic["type"]=="image":
                    pic["quality"] = quality(path/pic["path"])
        if recheck_limit and videos and videos.get(cam):
            original_times = [[evidence[k]["start_s"] for k in (r["frames"].keys() or r["evidence"])] for r in rows]
            recheck(path,videos[cam],rows,evidence,provider,recheck_limit)
            write_json(path/"evidence_index.json",evidence)

        write_json(out / f"extracted_{cam}.json", {"observations": rows})
        groups[cam] = []
        for row_num,row in enumerate(rows):
            keys = row["frames"].keys() or [k for k in row["evidence"] if evidence[k]["type"] == "image"]
            times = [evidence[k]["start_s"] + (offset_b if cam == "B" else 0)
                     for k in keys or row["evidence"]]
            if recheck_limit and videos and videos.get(cam):
                times = [t+(offset_b if cam=="B" else 0) for t in original_times[row_num]]
            graded = dict(score(row, evidence), times=times)
            if not legacy:
                graded.update(strength(graded,evidence))
                if graded["index"] is not None and graded["index"]<70 and not graded["review"]:
                    graded["review"]="综合证据分偏低，请核对原始记录。"
                graded["diagnostics"] = diagnostics(graded,evidence)
                if any(q["brightness"]<25 or q["brightness"]>235 or q["edge_std"]<5
                       for q in graded["diagnostics"]["quality"] if q):
                    graded["review"] += " 存在过暗、过亮或低细节画面，请核对。"
            # Unassessed stills are visible for review but cannot affect scores or pairing.
            for key in graded.pop("preview_keys", []):
                graded["frames"][key] = {"score": None, "reason": "原片补帧，未经模型判断，不计分"}
                graded["evidence"].append(key)
            groups[cam].append(graded)
        write_json(out / f"scored_{cam}.json", groups[cam])
    events = fuse(groups["A"], groups.get("B"), tolerance, provider)
    info = {"mode": "model_api" if provider else "imported_observations", "model": model,
            "simulation": simulation, "offset_b": offset_b, "tolerance": tolerance,
            "reference_context_provided": bool(reference and provider),
            "cameras": list(roots)}
    if videos and recheck_limit and not provider:
        info["preview_only"] = True
    meta = primary.meta.to_dict()
    save_note(out, meta, events, info)
    write_json(out / "sources.json", {cam: {"root": str(path), "index": indexes[cam]}
                                      for cam, path in roots.items()})
    if not camera_b and out.resolve() == root:
        note = [dict(e["views"]["A"], start_s=e["start_s"], review=e["review"]) for e in events]
        questions = [{"question": r["review"], "evidence": r["evidence"]} for r in note if r["review"]]
        markdown(root, primary, indexes["A"], note, questions)
    if materials:
        info["materials"] = {k:({a:b for a,b in v.items() if a not in ("text","pages")})
                             for k,v in materials.items() if isinstance(v,dict)}
    render(out, meta, info, events, indexes, roots)
    calls = out / "model_calls.jsonl"
    if provider and calls.exists():
        print(calls)
    print(out / "draft_report.html")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--observations", type=Path)
    source.add_argument("--model")
    parser.add_argument("--base-url")
    parser.add_argument("--reference", type=Path, help="optional reference text")
    parser.add_argument("--camera-b", type=Path)
    parser.add_argument("--observations-b", type=Path)
    parser.add_argument("--offset-b", type=float, default=0.0, help="seconds to add to B")
    parser.add_argument("--tolerance", type=float, default=2.0)
    parser.add_argument("--batch-size", type=int, default=6)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--simulation", action="store_true")
    args = parser.parse_args()
    try:
        build_report(**{("root" if k == "run" else k): v for k, v in vars(args).items()})
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
