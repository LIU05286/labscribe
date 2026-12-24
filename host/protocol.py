"""Read optional background documents separately from experimental observations."""
import base64
import csv
import io
import math
from pathlib import Path


def parse_file(name, data, role):
    if len(data)>8*1024**2:
        raise ValueError("单个附件最大 8 MiB")
    ext = Path(name).suffix.lower()
    if role=="instrument":
        if ext==".csv":
            rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
        elif ext==".xlsx":
            from openpyxl import load_workbook
            sheet = load_workbook(io.BytesIO(data),read_only=True,data_only=True).active
            rows = sheet.values
        else:
            raise ValueError("仪器数据请上传 CSV 或 XLSX")
        header = next(rows, ())
        if len(header)<2:
            raise ValueError("表格需要首行列名和至少两列数据")
        series = []
        for i,row in enumerate(rows,2):
            if not any(v is not None and v!="" for v in row):
                continue
            if i>2001:
                raise ValueError("请将仪器数据分段至 2000 行以内")
            try:
                x,y = float(row[0]), float(row[1])
                if not math.isfinite(x) or not math.isfinite(y):
                    raise ValueError
            except (IndexError, TypeError, ValueError) as exc:
                raise ValueError(f"仪器表第 {i} 行前两列须为有限数字") from exc
            series.append([x,y])
        if not series:
            raise ValueError("未读到数据")
        return {"file":name,"axes":[str(c) for c in header[:2]],"values":series}
    chunks=[]
    if ext==".pdf":
        from pypdf import PdfReader
        pages = PdfReader(io.BytesIO(data)).pages
        chunks=[{"label":f"第 {i} 页","text":v} for i,page in enumerate(pages,1)
                if (v:=page.extract_text().strip())]
        text="\n".join(c["text"] for c in chunks)
    elif ext==".docx":
        from docx import Document
        text = "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    elif ext in (".md",".txt"):
        text = data.decode("utf-8-sig")
    else:
        raise ValueError("支持 TXT、MD、PDF 和 DOCX")
    if not text.strip():
        raise ValueError("没有可提取的文字，扫描件请先 OCR")
    if role=="background":
        return {"file":name,"pages":chunks or [{"label":"正文","text":text}]}
    return {"file":name,"text":text[:16000],"truncated":len(text)>16000}


def attachments(payload):
    out = {}
    for role in ("protocol","background","instrument","template"):
        if item:=payload.get(role):
            try:
                out[role] = parse_file(Path(item["name"]).name,
                                       base64.b64decode(item["data"],validate=True),role)
            except Exception as exc:
                raise ValueError(f"{role} 读取失败，{exc}") from exc
    if payload.get("notes"):
        out["notes"] = str(payload["notes"])[:4000]
    return out


def context(path: Path | None) -> dict:
    if path is None:
        return {}
    return {"reference_context":parse_file(path.name,path.read_bytes(),"protocol")}
