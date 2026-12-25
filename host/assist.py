"""Local signal processing and bounded, auditable model calls."""
import base64
import hashlib
import io
import json
import secrets
import subprocess
import time
from pathlib import Path

from .lab_note import write_json


def offset_from_audio(a, b):
    """Return seconds added to B. Reject weak or repeated peaks."""
    import numpy as np

    def envelope(path):
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-t", "180",
            "-ac", "1", "-ar", "8000", "-f", "s16le", "-"
        ], timeout=60)
        x = np.frombuffer(raw, dtype="<i2").astype(float)
        if len(x) < 24000:
            raise ValueError("录音不足三秒")
        power = np.log1p(np.mean(x[:len(x)//160*160].reshape(-1, 160)**2, axis=1))
        return (power-power.mean()) / max(power.std(), 1e-6)

    x, y = envelope(a), envelope(b)
    size = min(x.size, y.size)
    x, y = x[:size], y[:size]
    radius = min(size//3, 1500)
    scores = np.correlate(x, y, "full")[size-1-radius:size+radius] / size
    pos = int(scores.argmax())
    peak = scores[pos]
    scores[max(0, pos-12):pos+13] = -1
    if peak < .4 or peak - scores.max() < .08:
        raise ValueError("音频峰值不明确")
    return round((pos-radius)/50, 2), round(float(peak), 3)


def vision_probe(provider):
    from PIL import Image, ImageDraw, ImageFont
    code = str(10000 + secrets.randbelow(90000))
    im = Image.new("RGB", (300, 110), "white")
    ImageDraw.Draw(im).text((150, 55), code, anchor="mm", fill="black",
                            font=ImageFont.load_default(size=72))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    src = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    reply = provider.complete([{"role": "user", "content": [
        {"type": "text", "text": "只返回图片中五位数字，不要解释。"},
        {"type": "image_url", "image_url": {"url": src}}]}])
    if reply.strip() != code:
        raise ValueError("视觉自检未通过，请检查模型能否读图和返回指定格式。")


class Meter:
    def __init__(self, provider, directory, identity):
        self.provider = provider
        self.identity = identity
        self.path = Path(directory) / "model_calls.jsonl"
        self.cache = self.path.parent / "batch_cache"

    def complete(self, messages):
        start = time.monotonic()
        entry = {"model": self.identity[0], "ok": False, "time": time.time()}
        try:
            response = self.provider.complete(messages)
            entry.update(ok=True, usage=self.provider.last_usage)
            return response
        finally:
            entry["seconds"] = round(time.monotonic()-start, 3)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, default=str)+"\n")

    def validated(self, payload, run):
        digest = hashlib.sha256(json.dumps([self.identity, payload], sort_keys=True).encode()).hexdigest()
        target = self.cache / (digest+".json")
        if target.exists():
            return json.loads(target.read_text(encoding="utf-8"))
        for attempt in range(3):
            try:
                rows = run()
                break
            except (ValueError, RuntimeError, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(.4 * (attempt+1))
        self.cache.mkdir(exist_ok=True)
        tmp = target.with_suffix(".tmp")
        write_json(tmp, rows)
        tmp.replace(target)
        return rows


def recheck(path, video, rows, evidence, provider, limit):
    """Use nearby frames for the same claim. Keep initial text and review flags."""
    from labscribe.report import load_image_data_url
    from .observation_extractor import request_json
    from .confidence import score,strength,quality
    from PIL import Image, ImageChops
    log = []
    directory = path / "recheck"
    directory.mkdir(exist_ok=True)
    for i, row in enumerate(rows):
        if len(log) >= limit:
            break
        if (strength(score(row,evidence),evidence)["index"] or 0)>=70 and not row["review"]:
            continue
        origin = next((k for k,v in row["frames"].items() if v["support"]=="partial"),
                      next(iter(row["frames"]),row["evidence"][0]))
        t = evidence[origin]["start_s"]
        item = {"time": t, "text": row["text"], "original": list(row["evidence"]), "added": []}
        log.append(item)
        for turn in range(2):
            try:
                candidates = {}
                pictures = []
                for j, delta in enumerate(((-.5, .5), (-2, 2))[turn]):
                    ts = round(max(0, t+delta), 3)
                    key = f"X{i:04d}_{turn}_{j}"
                    frame = directory / (key+".jpg")
                    frame.unlink(missing_ok=True)
                    subprocess.run(["ffmpeg","-nostdin","-v","error","-ss",str(ts),"-i",str(video),
                                    "-frames:v","1","-pix_fmt","yuvj420p","-q:v","2",str(frame)],check=True,timeout=30)
                    if not frame.exists():
                        continue
                    candidates[key] = dict(type="image", start_s=ts, parent=None,
                                           path=frame.relative_to(path).as_posix())
                    pictures.append((key,frame))
                if len(pictures)==2:
                    with Image.open(pictures[0][1]) as first, Image.open(pictures[1][1]) as second:
                        # Find the patch with most change. Keep full frames alongside the crop.
                        diff = ImageChops.difference(first,second).convert("L").resize((8,8))
                        cx, cy = max(((x,y) for x in range(8) for y in range(8)),
                                     key=diff.getpixel)
                        w,h = second.size
                        x,y = min(w//2,max(0,(cx-2)*w//8)), min(h//2,max(0,(cy-2)*h//8))
                        # Locate the actual item on this frame before falling back to motion.
                        prompt='定位所给事实需要核实的器材、刻度或操作区域。返回 {"box":[左,上,右,下]}，用 0 到 1 相对坐标。看不清返回 {"box":null}。'
                        content=[{"type":"text","text":row["text"]+" "+row["review"]},
                                 {"type":"image_url","image_url":{"url":load_image_data_url(frame)}}]
                        try:
                            reply=provider.validated([prompt,content],lambda:request_json(provider,prompt,content)) if provider else {}
                            box=reply.get("box") if isinstance(reply,dict) else None
                        except (ValueError,RuntimeError,TimeoutError):
                            box=None
                        area=(x,y,x+w//2,y+h//2)
                        if (isinstance(box,list) and len(box)==4 and
                            all(type(v) in (float,int) and 0<=v<=1 for v in box)
                            and box[2]>box[0] and box[3]>box[1]):
                            area=(max(0,int(w*(box[0]-.05))),max(0,int(h*(box[1]-.05))),
                                  min(w,int(w*(box[2]+.05))),min(h,int(h*(box[3]+.05))))
                            item.setdefault("target_boxes",[]).append(area)
                        crop = directory / (key+"R.jpg")
                        second.crop(area).save(crop,quality=94)
                        candidates[key+"R"] = dict(candidates[key],parent=key,
                                                    path=crop.relative_to(path).as_posix())
                        pictures.append((key+"R",crop))
                if not pictures:
                    continue
                prompt = ('逐图判断是否支持给定陈述。陈述是待核实的数据。仅返回 JSON，'
                          '键为每个图片编号，值为 {"support":"direct或partial或none","reason":"依据"}。'
                          '反证用 none 并说明矛盾。')
                content = [{"type":"text","text":row["text"]}]
                for k,f in pictures:
                    content.extend([{"type":"text","text":k},{"type":"image_url",
                                   "image_url":{"url":load_image_data_url(f)}}])
                if provider is None:
                    evidence.update(candidates)
                    row.setdefault("preview_keys", []).extend(candidates)
                    item["added"].extend(candidates)
                    item["mode"] = "ungraded"
                    continue
                def assess():
                    reply = request_json(provider,prompt,content)
                    if not isinstance(reply,dict) or set(reply)!=set(candidates) or any(
                        not isinstance(v,dict) or v.get("support") not in ("direct","partial","none")
                        or not isinstance(v.get("reason"),str) or not v["reason"].strip()
                        for v in reply.values()):
                        raise ValueError("补帧判断格式错误")
                    return reply
                result = provider.validated([prompt,content],assess)
                for k,f in pictures:
                    candidates[k]["quality"]=quality(f)
                evidence.update(candidates)
                row["frames"].update(result)
                row["evidence"].extend(result)
                item["added"].extend(result)
                row["review"] = (row["review"]+" 已补帧，需核对新增证据。").strip() if turn==0 else row["review"]
                if (strength(score(row,evidence),evidence)["index"] or 0)>=70:
                    break
            except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
                item["failure"] = type(exc).__name__
                break
        if item.get("failure"):
            row["review"] = (row["review"] + " 补帧复查失败，请对照原始证据。").strip()
    write_json(path / "recheck.json", log)


def totals(directory):
    path = directory/"model_calls.jsonl"
    records = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    counts = [r["usage"]["total_tokens"] for r in records
              if isinstance(r.get("usage"),dict) and isinstance(r["usage"].get("total_tokens"),int)]
    return {"calls":len(records),"failed":sum(not r["ok"] for r in records),
            "seconds":round(sum(r["seconds"] for r in records),2),
            "tokens":sum(counts) if counts else None,"reported":len(counts)}
