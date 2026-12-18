"""Ordinal visual evidence per claim. Speech and repeated frames never add points."""
LEVEL = {"none": 0, "partial": 1, "direct": 2}


def score(record, evidence):
    frames = {}
    for key in record["evidence"]:
        if evidence[key]["type"] != "image":
            continue
        detail = record["frames"].get(key)
        frames[key] = ({"score": LEVEL[detail["support"]], "reason": detail["reason"]}
                       if detail else {"score": None, "reason": "旧记录没有逐帧判断"})
    grades = [v["score"] for v in frames.values() if v["score"] is not None]
    return {**record, "frames": frames, "score": max(grades, default=None)}
