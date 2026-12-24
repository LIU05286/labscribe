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


def diagnostics(row, evidence):
    """Separate observable quality dimensions from ordinal semantic support."""
    pics = [evidence[k] for k in row["frames"]]
    n_direct = len({evidence[k].get("parent") or k for k,v in row["frames"].items()
                    if v["score"]==2})
    return {
        "direct": n_direct,
        "speech": sum(evidence[k]["type"]=="speech" for k in row["evidence"]),
        "times": len({v["start_s"] for v in pics}),
        "quality": [v["quality"] for v in pics if v.get("quality")],
        "reading": f"{row['number']} {row['unit']}" if row["kind"]=="measurement" else "",
    }


def quality(path):
    from PIL import Image, ImageFilter, ImageStat
    try:
        with Image.open(path) as image:
            image.thumbnail((480,480))
            gray = image.convert("L")
            brightness = round(ImageStat.Stat(gray).mean[0])
            edges = round(ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).stddev[0],1)
            return {"brightness":brightness,"edge_std":edges}
    except OSError:
        return {}
