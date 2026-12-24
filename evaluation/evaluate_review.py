"""Compare manually adjudicated predictions with independent event labels."""
import argparse
import json
from pathlib import Path


def evaluate(events, truth, assignments):
    ids = {e["id"]:e for e in events}
    if set(assignments)!=set(ids) or len(ids)!=len(events):
        raise ValueError("对照表须覆盖所有预测事件，误报填 null")
    actual = {r["id"]:r for r in truth}
    if not actual or len(actual)!=len(truth):
        raise ValueError("标准答案不能为空或重复")
    used = set()
    matches = 0
    conflicts = 0
    missed_conflicts = 0
    for i,event in ids.items():
        target = assignments[i]
        conflicts += event["relation"]=="conflict"
        if target is None:
            continue
        if target not in actual or target in used:
            raise ValueError("匹配必须一一对应，重复识别按误报处理")
        label = actual[target]
        if event["kind"]!=label["kind"] or not label["start_s"]<=event["start_s"]<=label["end_s"]:
            raise ValueError("匹配的时间或类别不一致")
        matches += 1
        used.add(target)
    for key,label in actual.items():
        if label.get("conflict") and not any(
            assignments[i]==key and e["relation"]=="conflict" for i,e in ids.items()
        ):
            missed_conflicts+=1
    return {"predicted":len(events),"truth":len(truth),"matches":matches,
            "precision":matches/len(events) if events else None,"recall":matches/len(truth),
            "flagged_conflicts":conflicts,"missed_conflicts":missed_conflicts,
            "review_count":sum(bool(e["review"]) for e in events)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("lab_note","truth","assignments"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    note,truth,assignments=[json.loads(p.read_bytes()) for p in vars(args).values()]
    print(json.dumps(evaluate(note["events"],truth,assignments),indent=2))
