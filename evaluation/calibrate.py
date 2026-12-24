"""Report observed precision by evidence band against independent labels."""
import argparse
import json
from pathlib import Path

if __package__:
    from .evaluate_review import evaluate
else:
    from evaluate_review import evaluate


def calibration(events, truth, assignments):
    report = evaluate(events, truth, assignments)
    groups = {k: [] for k in ("0-49", "50-69", "70-84", "85-100", "unscored")}
    for event in events:
        score = event["combined_index"]
        band = "unscored"
        if score is not None:
            if type(score) is not int or not 0 <= score <= 100:
                raise ValueError("分数范围错误")
            band = next(k for k in groups if score <= int(k.split("-")[-1]))
        groups[band].append(assignments[event["id"]] is not None)
    report["bands"] = {
        k: {"n": len(v), "correct": sum(v), "precision": sum(v)/len(v) if v else None}
        for k, v in groups.items()
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("lab_note", "truth", "assignments"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    note, truth, assignments = [json.loads(p.read_bytes()) for p in vars(args).values()]
    print(json.dumps(calibration(note["events"], truth, assignments), indent=2))
