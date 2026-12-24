"""Ordinal visual evidence per claim. Keep raw frame grades separate from the aggregate index."""
LEVEL = {"none": 0, "partial": 1, "direct": 2}


def score(record, evidence):
    frames = {}
    for key in record["evidence"]:
        if evidence[key]["type"] != "image":
            continue
        detail = record["frames"].get(key)
        frames[key] = ({**{k:detail[k] for k in ("box","occluded") if k in detail},"score": LEVEL[detail["support"]], "reason": detail["reason"]}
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
            focus = ImageStat.Stat(gray.filter(ImageFilter.Kernel((3,3),(0,-1,0,-1,4,-1,0,-1,0),1,128))).var[0]
            return {"brightness":brightness,"edge_std":edges,"focus":round(focus,1)}
    except OSError:
        return {}


def strength(row, evidence):
    """Ordinal evidence index. Never interpret as a probability."""
    grades = []
    support_times = set()
    qualities = []
    for key, frame in row["frames"].items():
        if frame["score"] is None:
            continue
        pic = evidence[key]
        q = pic.get("quality") or {}
        clarity = 1
        if q:
            clarity = min(1, q["brightness"]/55, (255-q["brightness"])/55,
                          q["edge_std"]/16, q.get("focus",100)/70)
        if frame["score"] == 2:
            support_times.add(pic["start_s"])
        region = frame.get("box")
        if region:
            area = (region[2]-region[0])*(region[3]-region[1])
            clarity *= min(1, (area/.015)**.5)
        if frame.get("occluded"):
            clarity *= .5
        grades.append((frame["score"]/2,clarity,bool(q)))
    if not grades:
        return {"index":None,"factors":{}}
    support,clarity,known = max(grades,key=lambda g:g[0]*(.5+.5*g[1]))
    weights = {"visual":35,"quality":20,"temporal":25,"speech":10,"repeat":10}
    if row["kind"] in ("equipment","material","measurement"):
        weights.update(quality=30,temporal=15)
    values = {"visual":support,"repeat":min(1,len(support_times)/2)}
    if known:
        values["quality"]=clarity
    for key in ("temporal","speech"):
        relation = row.get(key+"_relation")
        available = (len({evidence[k]["start_s"] for k in row["frames"]})>1
                     if key=="temporal" else any(evidence[k]["type"]=="speech" for k in row["evidence"]))
        if available and relation in ("same","conflict"):
            values[key]=int(relation=="same")
    value = sum(weights[k]*v for k,v in values.items())/sum(weights[k] for k in values)
    cap = min(1,support*1.2,.5+.5*clarity)
    if any(values.get(k)==0 for k in ("temporal","speech")):
        cap=min(cap,.49)
    return {"index":round(100*min(cap,value)),
            "factors":{k:round(100*v) for k,v in values.items()}}
