from __future__ import annotations

import html
import json
from pathlib import Path

from .models import FrameRecord, Timeline
from .report.prompt import format_seconds

_PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · LabScribe 科学报告</title>
<style>
:root{
  --ink:#121212;--ink-2:#2b2b2b;--muted:#6b6b6b;--faint:#9b9b9b;
  --line:#e2e2e2;--line-2:#cdcdcd;--rule:#121212;
  --bg:#ffffff;--panel:#f2f2f2;--panel-2:#f8f8f8;
  --red:#cc2027;--red-dark:#a8161c;--black:#0d0d0d;
  --sans:"Roboto","Helvetica Neue","Segoe UI",Arial,"PingFang SC","Microsoft YaHei",sans-serif;
  --serif:Georgia,"Times New Roman","Noto Serif SC","Source Han Serif SC","Songti SC",STSong,serif;
  --logo:"Times New Roman",Didot,"Bodoni 72",Georgia,serif;
  --mono:ui-monospace,SFMono-Regular,Consolas,monospace;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 var(--sans);-webkit-font-smoothing:antialiased}
header.topbar{position:sticky;top:0;z-index:30;height:64px;background:var(--black);color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 max(32px,calc((100vw - 1280px)/2));gap:16px}
.brand{display:flex;align-items:center;gap:14px}
.logo{font-family:var(--logo);font-size:29px;font-weight:400;letter-spacing:-.025em;line-height:1}
.header-sub{font:700 11.5px var(--sans);text-transform:uppercase;letter-spacing:.1em;color:#b5b5b5;border-left:1px solid #333;padding-left:14px}
.top-actions{display:flex;gap:10px}
.top-btn{border:1px solid #444;background:transparent;color:#fff;border-radius:999px;padding:7px 16px;font:700 11.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;cursor:pointer}
.top-btn:hover{background:#242424}
.top-btn.red{background:var(--red);border-color:var(--red)}
.top-btn.red:hover{background:var(--red-dark)}
.hero{max-width:1280px;margin:0 auto;padding:34px 32px 24px}
.kicker{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.1em;color:var(--red);margin-bottom:8px}
.hero h1{font:800 34px/1.15 var(--sans);letter-spacing:-.015em;margin:0 0 14px;max-width:900px}
.hero-meta{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--muted);padding-top:12px;border-top:1px solid var(--line-2)}
.layout{max-width:1280px;margin:0 auto;padding:0 32px 48px;display:grid;grid-template-columns:minmax(0,1.18fr) minmax(320px,.82fr);gap:44px;align-items:start}
.card{min-width:0}
.card-head{display:flex;align-items:center;justify-content:space-between;border-top:4px solid var(--rule);padding:10px 0 14px;border-bottom:1px solid var(--line);margin-bottom:22px}
.card-head h2{font:800 18px var(--sans);text-transform:uppercase;letter-spacing:.01em;margin:0}
.toggle-btn{border:1px solid var(--ink);background:#fff;color:var(--ink);border-radius:999px;padding:4px 12px;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;cursor:pointer}
.toggle-btn:hover{background:var(--ink);color:#fff}
.md-body{font:16.5px/1.85 var(--serif);color:var(--ink-2)}
.md-body h1{font:800 28px/1.2 var(--sans);color:var(--ink);margin:28px 0 12px}
.md-body h2{font:800 20px/1.25 var(--sans);color:var(--ink);border-top:3px solid var(--rule);padding-top:10px;margin:34px 0 12px}
.md-body h3{font:700 16px/1.3 var(--sans);color:var(--ink);margin:22px 0 8px}
.md-body p{margin:0 0 14px}
.md-body ul,.md-body ol{margin:0 0 14px;padding-left:22px}
.md-body li{margin:4px 0}
.md-body blockquote{margin:16px 0;padding:12px 18px;background:var(--panel);border-left:3px solid var(--red);font-style:italic}
.md-body code{font:13px var(--mono);background:var(--panel);padding:1px 5px}
.md-body table{width:100%;border-collapse:collapse;margin:18px 0;font:14px/1.5 var(--sans)}
.md-body th{text-align:left;font-weight:700;border-top:2px solid var(--rule);border-bottom:1px solid var(--rule);padding:8px 10px;background:var(--panel-2)}
.md-body td{border-bottom:1px solid var(--line);padding:8px 10px;vertical-align:top}
.report-raw{white-space:pre-wrap;word-break:break-word;font:13px/1.7 var(--mono);background:var(--panel-2);padding:20px;margin:0;border:1px solid var(--line)}
.hidden{display:none!important}
.viewer{position:sticky;top:84px}
.viewer img{display:block;width:100%;max-height:52vh;object-fit:contain;background:#111;border:0}
.caption{font:700 18px/1.3 var(--sans);margin:14px 0 4px}
.path{font:11.5px/1.5 var(--mono);color:var(--muted);word-break:break-all}
.meta{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:8px 0 14px}
.viewer h3{font:700 12px var(--sans);text-transform:uppercase;letter-spacing:.08em;border-top:1px solid var(--line);padding-top:14px;margin:18px 0 10px}
.transcript{border-left:3px solid var(--red);padding:10px 14px;margin:8px 0;background:var(--panel);font:italic 14.5px/1.65 var(--serif)}
.transcript time{display:block;font:700 11px var(--mono);font-style:normal;color:var(--red);margin-bottom:3px}
.empty{font:italic 14px var(--serif);color:var(--muted);padding:10px 0}
.rois a{display:inline-block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--red);margin:0 12px 6px 0}
.evidence{max-width:1280px;margin:0 auto;padding:0 32px 48px}
.strip{display:flex;gap:10px;overflow-x:auto;padding:4px 0 10px}
.thumb{flex:0 0 156px;border:0;background:var(--panel);padding:6px;cursor:pointer;color:var(--ink);text-align:left;transition:background .15s}
.thumb:hover{background:#e7e7e7}
.thumb.active{background:#fff;box-shadow:inset 0 0 0 2px var(--red)}
.thumb img{width:100%;height:88px;object-fit:cover;background:#111;display:block}
.thumb span{display:block;font:700 11.5px var(--sans);margin-top:6px}
.thumb small{display:block;font:10.5px var(--mono);color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
footer{border-top:1px solid var(--line);text-align:center;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--muted);padding:22px 20px 32px}
@media(max-width:950px){.layout{grid-template-columns:1fr;padding:0 18px 32px}.hero,.evidence{padding-left:18px;padding-right:18px}.viewer{position:static}}
@media print{header.topbar,.top-actions,.toggle-btn,.viewer,.evidence{display:none!important}.layout{display:block;padding:0}.hero{padding:0 0 16px}.card-head{border-top:2px solid #000}.md-body{font-size:11.5pt}}
</style>
</head>
<body>
<header class="topbar">
  <div class="brand"><div class="logo">LabScribe</div><div class="header-sub">Scientific Report</div></div>
  <div class="top-actions"><button class="top-btn red" onclick="window.print()">打印 / 存为 PDF</button></div>
</header>
<div class="hero">
  <div class="kicker">EXPERIMENTAL REPORT · 标准科学报告</div>
  <h1>__TITLE__</h1>
  <div class="hero-meta">ID: __EXPERIMENT__ &nbsp;|&nbsp; PROVIDER: __PROVIDER__ &nbsp;|&nbsp; REPRESENTATIVE FRAMES: __COUNT__</div>
</div>
<main class="layout">
  <section class="card">
    <div class="card-head"><h2>实验报告草稿</h2><button id="toggle-md" class="toggle-btn" type="button">查看源码</button></div>
    <div id="md-view" class="md-body"></div>
    <pre id="raw-md" class="report-raw hidden">__REPORT__</pre>
  </section>
  <section class="card viewer">
    <div class="card-head"><h2>证据核验</h2></div>
    <img id="frame" alt="选择下方证据帧进行核验">
    <div class="caption" id="caption">请选择证据帧</div>
    <div class="path" id="path"></div>
    <div class="meta" id="meta"></div>
    <div id="rois" class="rois"></div>
    <h3>邻近旁白（±3 秒）</h3>
    <div id="utterances"></div>
  </section>
</main>
<section class="evidence">
  <div class="card-head"><h2>代表关键帧（__COUNT__ 帧）</h2></div>
  <div class="strip" id="strip"></div>
</section>
<footer>LabScribe · 模型输出仅为草稿，关键读数与结论必须经实验员确认</footer>
<script>
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
function inlineMd(s){
  return esc(s).replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>').replace(/\*([^*]+)\*/g,'<em>$1</em>');
}
function renderMd(src){
  const lines=src.replace(/\r\n/g,'\n').split('\n');
  let out='',inUl=false,inOl=false,inTbl=false;
  const close=()=>{if(inUl){out+='</ul>';inUl=false;}if(inOl){out+='</ol>';inOl=false;}if(inTbl){out+='</tbody></table>';inTbl=false;}};
  for(let i=0;i<lines.length;i++){
    const l=lines[i];
    if(!l.trim()){close();continue;}
    if(l.trim().startsWith('|')&&l.includes('|')){
      const cells=l.trim().replace(/^\||\|$/g,'').split('|').map(c=>c.trim());
      if(!inTbl){
        close();
        if(lines[i+1]&&/^\|?[\s:-]+\|/.test(lines[i+1].trim())){i++;}
        out+='<table><thead><tr>'+cells.map(c=>'<th>'+inlineMd(c)+'</th>').join('')+'</tr></thead><tbody>';
        inTbl=true;
      }else{
        out+='<tr>'+cells.map(c=>'<td>'+inlineMd(c)+'</td>').join('')+'</tr>';
      }
      continue;
    }
    if(inTbl){out+='</tbody></table>';inTbl=false;}
    if(/^[-*]\s+/.test(l)){if(inOl){out+='</ol>';inOl=false;}if(!inUl){out+='<ul>';inUl=true;}out+='<li>'+inlineMd(l.replace(/^[-*]\s+/,''))+'</li>';continue;}
    if(/^\d+\.\s+/.test(l)){if(inUl){out+='</ul>';inUl=false;}if(!inOl){out+='<ol>';inOl=true;}out+='<li>'+inlineMd(l.replace(/^\d+\.\s+/,''))+'</li>';continue;}
    close();
    const hm=l.match(/^(#{1,3})\s+(.*)$/);
    if(hm){out+='<h'+hm[1].length+'>'+inlineMd(hm[2])+'</h'+hm[1].length+'>';continue;}
    if(l.startsWith('> ')){out+='<blockquote>'+inlineMd(l.slice(2))+'</blockquote>';continue;}
    out+='<p>'+inlineMd(l)+'</p>';
  }
  close();return out;
}
const raw=document.getElementById('raw-md').textContent;
document.getElementById('md-view').innerHTML=renderMd(raw);
let showRaw=false;
document.getElementById('toggle-md').onclick=()=>{
  showRaw=!showRaw;
  document.getElementById('raw-md').classList.toggle('hidden',!showRaw);
  document.getElementById('md-view').classList.toggle('hidden',showRaw);
  document.getElementById('toggle-md').textContent=showRaw?'渲染视图':'查看源码';
};
const evidence=__EVIDENCE__;
const strip=document.getElementById('strip');
evidence.forEach((item,index)=>{const button=document.createElement('button');button.className='thumb';button.dataset.index=index;
const image=document.createElement('img');image.src=item.path;image.loading='lazy';image.alt=item.label;
const label=document.createElement('span');label.textContent=item.label+(item.critical?' · 关键':'');
const path=document.createElement('small');path.textContent=item.path;button.append(image,label,path);button.onclick=()=>selectEvidence(index);strip.appendChild(button);});
function selectEvidence(index){const item=evidence[index];document.querySelectorAll('.thumb').forEach((el,i)=>el.classList.toggle('active',i===index));
document.getElementById('frame').src=item.path;document.getElementById('caption').textContent=item.label+' · '+item.camera;
document.getElementById('path').textContent=item.path;document.getElementById('meta').textContent=`capture=${item.capture_reason} · motion=${item.motion.toFixed(3)} · sharpness=${item.sharpness.toFixed(1)}`;
const rois=document.getElementById('rois');rois.replaceChildren();item.rois.forEach(path=>{const link=document.createElement('a');link.href=path;link.target='_blank';link.textContent='打开 ROI：'+path.split('/').pop();rois.appendChild(link);});
const utterances=document.getElementById('utterances');utterances.replaceChildren();if(!item.utterances.length){const empty=document.createElement('div');empty.className='empty';empty.textContent='该代表帧附近没有旁白转写。';utterances.appendChild(empty);}
item.utterances.forEach(text=>{const block=document.createElement('div');block.className='transcript';const time=document.createElement('time');time.textContent=text.time;const body=document.createElement('div');body.textContent=text.text;block.append(time,body);utterances.appendChild(block);});}
if(evidence.length)selectEvidence(0);
</script>
</body></html>
"""


def write_review(
    session_dir: Path,
    timeline: Timeline,
    selected_frames: tuple[FrameRecord, ...],
    report_path: Path,
    output_path: Path,
    *,
    provider: str,
) -> Path:
    """Write a self-contained evidence review page for one session."""
    evidence: list[dict[str, object]] = []
    for frame in selected_frames:
        nearby = [
            item
            for item in timeline.utterances
            if item.start_s <= frame.timestamp_s + 3.0
            and item.end_s >= frame.timestamp_s - 3.0
        ]
        evidence.append(
            {
                "timestamp_s": frame.timestamp_s,
                "label": format_seconds(frame.timestamp_s),
                "path": frame.path,
                "camera": frame.camera,
                "critical": frame.critical,
                "capture_reason": frame.capture_reason,
                "motion": frame.motion,
                "sharpness": frame.sharpness,
                "rois": list(frame.rois),
                "utterances": [
                    {
                        "time": f"{format_seconds(item.start_s)}–{format_seconds(item.end_s)}",
                        "text": item.text,
                    }
                    for item in nearby
                ],
            }
        )
    report = html.escape(report_path.read_text(encoding="utf-8"))
    replacements = {
        "__TITLE__": html.escape(timeline.meta.title),
        "__EXPERIMENT__": html.escape(timeline.meta.experiment_id),
        "__PROVIDER__": html.escape(provider),
        "__COUNT__": str(len(selected_frames)),
        "__REPORT__": report,
        "__EVIDENCE__": json.dumps(evidence, ensure_ascii=False).replace("</", "<\\/"),
    }
    page = _PAGE
    for key, value in replacements.items():
        page = page.replace(key, value)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(page, encoding="utf-8")
    return output_path
