CONSOLE_PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LabScribe · 多模态实验助手</title>
<style>
/* ==== LabScribe editorial theme (inspired by science.org) ==== */
:root{
  --ink:#121212;--ink-2:#2b2b2b;--muted:#6b6b6b;--faint:#9b9b9b;
  --line:#e2e2e2;--line-2:#cdcdcd;--rule:#121212;
  --bg:#ffffff;--panel:#f2f2f2;--panel-2:#f8f8f8;
  --red:#cc2027;--red-dark:#a8161c;--red-tint:#fbecec;
  --black:#0d0d0d;--ok:#2f7d4a;
  --sans:"Roboto","Helvetica Neue","Segoe UI",Arial,"PingFang SC","Microsoft YaHei",sans-serif;
  --serif:Georgia,"Times New Roman","Noto Serif SC","Source Han Serif SC","Songti SC",STSong,serif;
  --logo:"Times New Roman",Didot,"Bodoni 72",Georgia,serif;
  --mono:ui-monospace,SFMono-Regular,Consolas,monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 var(--sans);-webkit-font-smoothing:antialiased}
button,input,select{font:inherit;color:inherit}
button{cursor:pointer}
code{font:12px var(--mono);background:var(--panel);padding:1px 5px}
a{color:inherit}

/* ---- Top navigation bar (black) ---- */
header.topbar{position:sticky;top:0;z-index:30;height:64px;background:var(--black);color:#fff;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding:0 32px}
.nav-left,.nav-right{display:flex;align-items:center;gap:26px}
.nav-right{justify-content:flex-end;gap:22px}
.burger-btn{width:40px;height:40px;border:0;border-radius:50%;background:transparent;display:inline-flex;align-items:center;justify-content:center;padding:0;transition:background .15s}
.burger-btn:hover{background:#242424}
.burger-btn.open{background:var(--red)}
.burger{width:20px;height:14px;display:inline-flex;flex-direction:column;justify-content:space-between}
.burger i{display:block;height:2px;background:#fff}
.drawer-bg{position:fixed;inset:64px 0 0 0;background:rgba(0,0,0,.45);z-index:40;opacity:0;pointer-events:none;transition:opacity .2s}
.drawer-bg.open{opacity:1;pointer-events:auto}
.drawer{position:fixed;top:64px;left:0;bottom:0;width:min(320px,86vw);background:#fff;color:var(--ink);z-index:41;border-right:1px solid var(--line);transform:translateX(-100%);transition:transform .22s ease;display:flex;flex-direction:column;overflow-y:auto}
.drawer.open{transform:translateX(0)}
.drawer-actions{padding:26px 24px 22px;display:flex;flex-wrap:wrap;gap:10px;border-bottom:1px solid var(--line)}
.drawer-list{padding:12px 0;display:grid}
.drawer-item{display:flex;align-items:center;justify-content:space-between;width:100%;border:0;background:transparent;text-align:left;text-decoration:none;color:var(--ink);padding:15px 24px;font:700 13px var(--sans);text-transform:uppercase;letter-spacing:.09em}
.drawer-item:hover{background:var(--panel)}
.drawer-item.on{background:var(--red);color:#fff}
.drawer-foot{margin-top:auto;padding:18px 24px;border-top:1px solid var(--line);font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.nav-link{color:#fff;text-decoration:none;text-transform:uppercase;font:700 13px var(--sans);letter-spacing:.08em;padding:22px 0 19px;border-bottom:3px solid transparent;background:none;border-top:0;border-left:0;border-right:0}
.nav-link:hover{border-bottom-color:#555}
.nav-link.on{border-bottom-color:var(--red)}
.logo{font-family:var(--logo);font-size:31px;font-weight:400;letter-spacing:-.025em;color:#fff;line-height:1;white-space:nowrap}
.nav-text{background:none;border:0;color:#fff;text-transform:uppercase;font:700 13px var(--sans);letter-spacing:.08em;padding:6px 0}
.nav-text:hover{color:#d6d6d6}
.pill-red{border:0;border-radius:999px;background:var(--red);color:#fff;text-transform:uppercase;font:700 12.5px var(--sans);letter-spacing:.06em;padding:10px 20px}
.pill-red:hover{background:var(--red-dark)}

/* ---- Sub bar (breadcrumb) ---- */
.subbar{border-bottom:1px solid var(--line)}
.subbar-in{max-width:1240px;margin:0 auto;padding:12px 32px;display:flex;align-items:center;justify-content:space-between;gap:16px;text-transform:uppercase;font:700 11.5px var(--sans);letter-spacing:.08em;color:var(--muted)}
.crumbs span{margin:0 8px;color:var(--faint)}
.crumbs b{color:var(--ink)}
.subbar .red{color:var(--red)}

/* ---- Page layout: main + right rail (Latest-news style) ---- */
.app{max-width:1240px;margin:0 auto;padding:36px 32px 24px;display:grid;grid-template-columns:minmax(0,1fr) 340px;grid-template-areas:"main side";gap:48px;align-items:start}
main{grid-area:main;min-width:0}
aside{grid-area:side;position:sticky;top:96px;max-height:calc(100vh - 116px);overflow:auto;padding-right:2px}
.aside-head{display:flex;align-items:flex-end;justify-content:space-between;border-top:4px solid var(--rule);padding-top:10px;margin-bottom:16px}
aside h2{font:800 22px/1.2 var(--sans);text-transform:uppercase;letter-spacing:-.005em;margin:0;color:var(--ink)}

/* Session list - gray blocks like "LATEST NEWS" */
.sessions{display:grid;gap:8px}
.session-wrap{position:relative;background:var(--panel);transition:background .15s}
.session-wrap:hover{background:#e9e9e9}
.session-wrap.active{background:#fff;box-shadow:inset 4px 0 0 var(--red),inset 0 0 0 1px var(--rule)}
.session{display:flex;flex-direction:column;gap:6px;width:100%;border:0;background:transparent;padding:14px 16px 14px 18px;text-align:left}
.session small{order:-1;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:44px}
.session-line{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}
.session strong{font:700 15px/1.35 var(--sans);color:var(--ink);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.del-btn{position:absolute;top:10px;right:10px;border:0;background:transparent;color:var(--faint);font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;padding:3px 4px}
.del-btn:hover{color:var(--red)}

/* ---- Sections (flat, rule-headed) ---- */
.card{background:transparent;border:0;margin:0 0 52px;padding:0;scroll-margin-top:88px}
@keyframes cardFlash{0%{background:var(--red-tint)}100%{background:transparent}}
.card.flash{animation:cardFlash .9s ease}
details.card>summary{list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:space-between;border-top:4px solid var(--rule);padding:10px 0 0;margin-bottom:22px;font:800 22px/1.2 var(--sans);text-transform:uppercase;color:var(--ink)}
details.card>summary::-webkit-details-marker{display:none}
details.card>summary::after{content:"+";font:400 26px/1 var(--sans);color:var(--ink)}
details.card[open]>summary::after{content:"−"}
.card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;border-top:4px solid var(--rule);padding:12px 0 18px;border-bottom:1px solid var(--line)}
.card-head h2{margin:0 0 8px;font:800 28px/1.18 var(--sans);letter-spacing:-.012em;color:var(--ink)}
.card-body{padding:22px 0 0}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:0;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}
.meta span{padding:0 10px;border-left:1px solid var(--line-2);line-height:1.1}
.meta span:first-child{padding-left:0;border-left:0;color:var(--red)}

/* ---- Tabs styled like nav ---- */
.tabs{display:flex;gap:28px;border-bottom:1px solid var(--line);margin-bottom:24px}
.tab{border:0;background:transparent;color:var(--muted);padding:10px 0 11px;margin-bottom:-1px;border-bottom:3px solid transparent;font:700 13px var(--sans);text-transform:uppercase;letter-spacing:.08em}
.tab:hover{color:var(--ink)}
.tab.on{color:var(--ink);border-bottom-color:var(--red)}

/* ---- Callouts ---- */
.info-box{background:var(--panel);padding:18px 22px;margin-bottom:22px;font:15px/1.65 var(--serif);color:var(--ink-2);border-left:3px solid var(--red)}
.info-box .hint{font-family:var(--sans)}
.sub-box{background:var(--panel-2);border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:18px 20px;margin-bottom:18px}

/* ---- Forms (underline inputs) ---- */
.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 28px}
.form-grid.three{grid-template-columns:repeat(3,minmax(0,1fr))}
.field{display:grid;gap:6px;align-content:start}
.field.full{grid-column:1/-1}
.field label{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--ink)}
.field input,.field select{width:100%;border:0;border-bottom:1.5px solid var(--ink);border-radius:0;padding:8px 2px 9px;background:transparent;color:var(--ink);font-size:15px}
.field select{appearance:none;-webkit-appearance:none;padding-right:26px;background:transparent url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%23121212' stroke-width='2'/%3E%3C/svg%3E") no-repeat right 4px center}
.field input::placeholder{font-family:var(--serif);font-style:italic;color:var(--faint)}
.field input:focus,.field select:focus{outline:none;border-bottom-color:var(--red)}
.field select:disabled{color:var(--faint);border-bottom-color:var(--line-2)}
.hint{font-size:12.5px;line-height:1.5;color:var(--muted)}
.actions{display:flex;align-items:center;gap:12px;margin-top:26px;flex-wrap:wrap}
.upload-row{margin:0 0 20px}
.status-text{font:italic 13px var(--serif);color:var(--muted)}
.check{display:inline-flex;align-items:center;gap:9px;cursor:pointer;font:700 12px var(--sans);text-transform:uppercase;letter-spacing:.06em}
.check input{width:16px;height:16px;margin:0;accent-color:var(--red)}

/* ---- Buttons (pills) ---- */
.primary,.secondary,.success-btn,.dark-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;border-radius:999px;text-transform:uppercase;font:700 12.5px var(--sans);letter-spacing:.06em;padding:10px 22px;text-decoration:none;transition:background .15s,color .15s,border-color .15s;line-height:1.2}
.primary{border:1px solid var(--red);background:var(--red);color:#fff}
.primary:hover:not(:disabled){background:var(--red-dark);border-color:var(--red-dark)}
.primary:disabled{opacity:.45;cursor:not-allowed}
.secondary{border:1px solid var(--ink);background:#fff;color:var(--ink)}
.secondary:hover:not(:disabled){background:var(--ink);color:#fff}
.secondary:disabled{opacity:.4;cursor:not-allowed}
.secondary.danger{border-color:var(--red);color:var(--red)}
.secondary.danger:hover:not(:disabled){background:var(--red);color:#fff}
.success-btn{border:1px solid var(--black);background:var(--black);color:#fff}
.success-btn:hover{background:#333}
.dark-btn{border:1px solid var(--black);background:var(--black);color:#fff}
.dark-btn:hover{background:#333}
.danger{color:var(--red)}
.btn-sm{padding:6px 14px;font-size:11px}

/* ---- Status pill ---- */
.pill{display:inline-flex;align-items:center;gap:6px;flex:0 0 auto;border:1px solid var(--line-2);border-radius:999px;padding:3px 10px;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--muted);background:#fff;white-space:nowrap}
.pill.draft{color:var(--ink);border-style:dashed;border-color:var(--ink);background:var(--panel-2)}
.pill.pending{color:var(--muted)}
.pill.running{color:var(--red);border-color:var(--red)}
.pill.running::before{content:"";width:6px;height:6px;border-radius:50%;background:var(--red);animation:blink 1.2s infinite}
.pill.success{background:var(--black);border-color:var(--black);color:#fff}
.pill.failed{background:var(--red);border-color:var(--red);color:#fff}
@keyframes blink{50%{opacity:.25}}

/* ---- Pipeline stages ---- */
.stages{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:18px;counter-reset:st}
.stage{border-top:3px solid #d8d8d8;padding:12px 0 0}
.stage strong{display:block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-bottom:6px}
.stage strong::before{counter-increment:st;content:counter(st,decimal-leading-zero);margin-right:8px;color:var(--faint)}
.stage small{display:block;font:700 14px/1.35 var(--sans);color:var(--ink);word-break:break-word}
.stage.running{border-top-color:var(--red)}
.stage.running strong,.stage.running small{color:var(--red)}
.stage.success{border-top-color:var(--black)}
.stage.failed{border-top-color:var(--red)}
.stage.failed small{color:var(--red);font-weight:500;font-size:13px}

/* ---- Misc ---- */
.error{background:var(--red-tint);border-left:3px solid var(--red);color:#8a1418;padding:12px 16px;margin-top:20px;white-space:pre-wrap;font-size:14px}
h3{font:800 16px var(--sans);text-transform:uppercase;letter-spacing:.02em;border-top:1px solid var(--line);padding-top:20px;margin:30px 0 12px}
.log{background:#111;color:#e2e2e2;border-radius:0;padding:18px 20px;min-height:170px;max-height:360px;overflow:auto;white-space:pre-wrap;word-break:break-word;font:12px/1.7 var(--mono);margin:0}
.empty{font:italic 16px/1.6 var(--serif);color:var(--muted);padding:34px 4px;text-align:left}
.notice{position:sticky;top:76px;z-index:20;background:var(--black);color:#fff;padding:12px 18px;margin-bottom:24px;font-size:14px}
.notice.error{background:var(--red);color:#fff;border:0;margin-top:0}
.hidden{display:none!important}
footer.site{border-top:1px solid var(--line);margin-top:20px}
footer.site .in{max-width:1240px;margin:0 auto;padding:22px 32px 34px;display:flex;justify-content:space-between;gap:16px;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
footer.site .logo{color:var(--ink);font-size:22px}

/* ---- Settings dialog (mobile-menu inspired) ---- */
dialog#settings-dialog{border:0;border-radius:2px;padding:0;width:min(900px,94vw);height:min(700px,90vh);color:var(--ink);box-shadow:0 30px 80px rgba(0,0,0,.35);overflow:hidden}
dialog#settings-dialog::backdrop{background:rgba(0,0,0,.6)}
.sd-wrap{display:grid;grid-template-columns:220px minmax(0,1fr);height:100%;background:#fff}
.sd-nav{background:#fff;border-right:1px solid var(--line);padding:26px 0;display:flex;flex-direction:column;gap:0}
.sd-nav h2{font:400 30px/1 var(--logo);letter-spacing:-.02em;margin:0 24px 24px}
.sd-tab{border:0;background:transparent;text-align:left;padding:16px 24px;color:var(--ink);font:700 13px var(--sans);text-transform:uppercase;letter-spacing:.09em}
.sd-tab:hover{background:var(--panel)}
.sd-tab.on{background:var(--red);color:#fff}
.sd-body{position:relative;overflow-y:auto;padding:22px 36px 40px}
.sd-top{display:flex;justify-content:flex-end;margin-bottom:2px}
.sd-close{border:0;background:transparent;font:300 28px/1 var(--sans);color:var(--ink);width:36px;height:36px}
.sd-close:hover{color:var(--red)}
.sd-title{font:800 22px/1.2 var(--sans);text-transform:uppercase;border-top:4px solid var(--rule);padding-top:10px;margin:0 0 8px}
.sd-sub{font:italic 15px var(--serif);color:var(--muted);margin:0 0 24px}
.p-list{display:grid;gap:0;border-top:1px solid var(--line)}
.p-card{border:0;border-bottom:1px solid var(--line);background:#fff}
.p-head{display:flex;align-items:center;justify-content:space-between;padding:18px 0}
.p-name{display:flex;align-items:center;gap:10px;font:700 17px var(--sans)}
.dot{width:8px;height:8px;border-radius:50%;border:1.5px solid var(--faint);display:inline-block}
.dot.on{background:var(--ok);border-color:var(--ok)}
.p-badge{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--red);background:none;padding:0}
.p-edit{background:var(--panel);margin:0 0 20px;padding:24px;display:grid;gap:18px}
.p-edit-title{font:800 18px var(--sans)}
.p-edit-title span{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-left:10px}
.p-label{display:block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;margin-bottom:6px;color:var(--ink)}
.p-input{width:100%;border:0;border-bottom:1.5px solid var(--ink);border-radius:0;padding:9px 10px;background:#fff;font-size:14px;color:var(--ink)}
.p-input::placeholder{font-family:var(--serif);font-style:italic;color:var(--faint)}
.p-input:focus{outline:none;border-bottom-color:var(--red)}
.p-custom summary{padding:4px 0;font:700 11.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--ink);border:0!important;list-style:none;cursor:pointer}
.p-custom summary::-webkit-details-marker{display:none}
.p-custom summary::before{content:"+ ";color:var(--red)}
.p-custom[open] summary::before{content:"− "}
.m-head{display:flex;align-items:center;justify-content:space-between;gap:12px}
.m-rows{display:grid;gap:6px;margin-top:10px}
.m-row{display:grid;grid-template-columns:22px 1fr 1fr 32px;gap:10px;align-items:center;border:1px solid var(--line);background:#fff;border-radius:0;padding:6px 8px}
.m-row input[type="radio"]{margin:0;accent-color:var(--red);cursor:pointer}
.m-row input[type="text"]{border:0;border-bottom:1px solid var(--line-2);border-radius:0;padding:6px 4px;background:#fff;font-size:13.5px;min-width:0;width:100%}
.m-row input[type="text"]:focus{outline:none;border-bottom-color:var(--red)}
.m-del{border:0;background:transparent;color:var(--faint);height:28px;font-size:15px}
.m-del:hover{color:var(--red)}
.p-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-top:1px solid #dcdcdc;padding-top:16px}
.p-foot-r{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.add-provider{display:block;margin:28px auto 0;border:1px solid var(--red);background:#fff;color:var(--red);border-radius:999px;padding:11px 28px;font:700 12.5px var(--sans);text-transform:uppercase;letter-spacing:.07em}
.add-provider:hover{background:var(--red);color:#fff}
.picker{background:var(--panel);padding:18px;margin-top:18px}
.picker .hint{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em}
.picker-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px;margin-top:12px}
.picker-item{border:1px solid var(--line);background:#fff;border-radius:0;padding:12px 14px;text-align:left;font:700 13px var(--sans)}
.picker-item:hover{border-color:var(--ink);box-shadow:inset 3px 0 0 var(--red)}
.fetch-box{border:1px solid var(--line);background:#fff;padding:14px;margin-top:10px}
.fetch-list{max-height:200px;overflow-y:auto;display:grid;gap:2px;margin:10px 0;padding-right:4px}
.fetch-row{display:flex;align-items:center;gap:9px;font-size:13px;padding:5px 6px;cursor:pointer;border-bottom:1px solid #f0f0f0}
.fetch-row:hover{background:var(--panel)}
.fetch-row input{margin:0;accent-color:var(--red)}
.gen-card{border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:22px 0}

@media(max-width:1020px){
  .app{grid-template-columns:1fr;grid-template-areas:"side" "main";gap:36px;padding:24px 20px}
  aside{position:static;max-height:none}
  .sessions{grid-template-columns:repeat(2,minmax(0,1fr))}
  header.topbar{padding:0 18px}
  .nav-left .nav-link:not(.on){display:none}
  .subbar-in{padding:10px 20px}
}
@media(max-width:720px){
  .stages{grid-template-columns:repeat(2,minmax(0,1fr))}
  .form-grid,.form-grid.three{grid-template-columns:1fr}
  .sessions{grid-template-columns:1fr}
  .logo{font-size:25px}
  .nav-right .nav-text{display:none}
  .sd-wrap{grid-template-columns:1fr}
  .sd-nav{flex-direction:row;border-right:0;border-bottom:1px solid var(--line);padding:0}
  .sd-nav h2{display:none}
  .m-row{grid-template-columns:20px 1fr 28px}
  .m-row input.m-disp{grid-column:2/3}
}
</style>
</head>
<body>
<header class="topbar">
  <div class="nav-left">
    <button id="menu-btn" class="burger-btn" type="button" aria-label="打开菜单" aria-expanded="false"><span class="burger" aria-hidden="true"><i></i><i></i><i></i></span></button>
    <a class="nav-link on" href="/">控制台</a>
  </div>
  <div class="logo">LabScribe</div>
  <div class="nav-right"></div>
</header>
<div id="nav-backdrop" class="drawer-bg"></div>
<nav id="nav-drawer" class="drawer" aria-label="主菜单">
  <div class="drawer-list" style="padding-top:0">
    <button id="open-settings" class="drawer-item on" type="button">模型设置</button>
    <button id="shutdown" class="drawer-item" type="button">退出</button>
  </div>
  <div class="drawer-foot">LabScribe · 正式版</div>
</nav>
<div class="subbar"><div class="subbar-in"><div class="crumbs">HOME<span>›</span>CONSOLE<span>›</span><b id="crumb-current">多模态实验助手</b></div><div class="red">正式版 · 多模态记录与核验</div></div></div>
<div class="app">
  <aside>
    <div class="aside-head">
      <h2>实验记录</h2>
      <button id="new-session-btn" class="primary btn-sm" type="button">+ 新建</button>
    </div>
    <div id="sessions" class="sessions"><div class="empty">正在读取…</div></div>
  </aside>
  <main>
    <div id="notice" class="notice hidden"></div>
    <section id="create-view" class="card hidden">
      <div class="card-head">
        <div><h2>新建实验</h2><div class="meta"><span>NEW EXPERIMENT</span><span>配置视频或 RDK 实时采集后启动流水线</span></div></div>
      </div>
      <div class="card-body">
        <div class="tabs" role="tablist">
          <button type="button" class="tab on" id="tab-video" data-mode="video">上传本地视频</button>
          <button type="button" class="tab" id="tab-rdk" data-mode="rdk">RDK 实时摄像头</button>
        </div>

        <form id="run-form">
          <div id="panel-video">
            <div class="actions upload-row">
              <input id="video-file" class="hidden" type="file" accept=".mp4,.mov,.mkv,.avi,.m4v,video/*" multiple>
              <button id="import-video" class="secondary" type="button">从电脑导入视频</button>
              <span id="upload-status" class="status-text">支持一次选择单个或多个视频文件（MP4 / MOV / MKV / AVI）</span>
            </div>
            <div class="form-grid" style="margin-bottom:12px">
              <div class="field"><label for="source">机位 A 视频（主视频，含语音）</label><select id="source"></select></div>
              <div class="field"><label for="capture">抽帧位置</label><select id="capture"><option value="local" selected>本机（推荐，内置 OpenCV）</option><option value="board">RDK S100（上传视频到板端抽帧）</option></select></div>
            </div>
            <div id="video-rdk-box" class="sub-box hidden">
              <div class="form-grid">
                <div class="field"><label for="vid-board">RDK SSH 地址</label><input id="vid-board" placeholder="sunrise@10.42.0.111" maxlength="200"></div>
                <div class="field"><label for="vid-remote-dir">板端项目目录</label><input id="vid-remote-dir" placeholder="labscribe" maxlength="200"></div>
              </div>
            </div>
            <div style="margin-bottom:12px">
              <label class="check"><input id="dual-toggle" type="checkbox">启用双机位（可选，上传机位 B 视频进行对照融合）</label>
            </div>
            <div id="dual-box" class="sub-box hidden">
              <div class="form-grid three">
                <div class="field"><label for="source-b">机位 B 视频</label><select id="source-b"></select><span class="hint">共用录音只在机位 A 上转写一次。</span></div>
                <div class="field"><label for="offset-b">时间偏移 offset_b（秒）</label><input id="offset-b" type="number" step="0.1" value="0"><span class="hint">B 时间 + offset_b = A 时间。</span></div>
                <div class="field"><label for="tolerance">匹配容差 tolerance（秒）</label><input id="tolerance" type="number" min="0" step="0.5" value="2"><span class="hint">此时间差内的同类动作尝试配对。</span></div>
              </div>
            </div>
          </div>

          <div id="panel-rdk" class="hidden">
            <div class="info-box">
              电脑将通过 SSH 连接本实验指定的 RDK S100，直接调用板端实时摄像头采集并回传关键帧，<b>无需本地上传视频</b>。<br>
              <span class="hint" style="color:#365374">提示：若板端未同时回传 <code>audio.wav</code>，将自动跳过语音转写并生成纯视觉时间轴。</span>
            </div>
            <div class="form-grid" style="margin-bottom:14px">
              <div class="field"><label for="rdk-board">RDK SSH 地址</label><input id="rdk-board" placeholder="sunrise@10.42.0.111" maxlength="200"><span class="hint">每次实验可独立填写不同板卡地址。</span></div>
              <div class="field"><label for="rdk-remote-dir">板端项目目录</label><input id="rdk-remote-dir" placeholder="labscribe" maxlength="200"><span class="hint">板端 <code>$HOME</code> 下的项目相对目录。</span></div>
              <div class="field"><label for="board-config">板端机位配置</label><select id="board-config"><option value="configs/board.toml">双机位（RealSense 435i + 455）</option><option value="configs/board_single.toml">单机位（board_single.toml）</option><option value="configs/board_gesture.toml">手势/单机位（board_gesture.toml）</option></select></div>
              <div class="field"><label for="duration">采集时长（秒）</label><input id="duration" type="number" min="5" max="7200" step="5" value="60"><span class="hint">到达时长后自动停止采集并回传。</span></div>
            </div>
          </div>

          <div class="form-grid">
            <div class="field"><label for="title">实验名称</label><input id="title" placeholder="留空自动命名" maxlength="160"></div>
            <div class="field"><label for="operator">操作者</label><input id="operator" value="local" maxlength="80"></div>
            <div class="field"><label for="provider">报告后端（模型商）</label><select id="provider"></select></div>
            <div class="field"><label for="run-model">使用模型</label><select id="run-model"></select></div>
            <div class="field full"><label for="report-mode">报告模式</label><select id="report-mode"><option value="scientific">标准科学报告（单次生成 Markdown + 只读核验）</option><option value="atomic_review">核对后生成科学报告（双机位、逐条评分、Word）</option></select></div>
            <div class="field"><label>每路画面预算</label><input type="number" id="budget" min="0" value="0"><span class="hint">0 按时长自动选择，标记画面始终保留。局部图及补帧另计。</span></div>
            <div class="field"><label>每批图片数</label><input type="number" id="batch" min="1" max="32" value="6"></div>
            <div class="field"><label>每路最多复查几项</label><input type="number" id="again" min="0" max="30" value="4"><span class="hint">仅核对模式可用，每项最多两轮，0 关闭。</span></div>
            <div class="field"><label class="check"><input type="checkbox" id="sync">双机位自动音频对时</label><span class="hint">无公共声音时使用手动偏移。</span></div>
            <details class="field full"><summary>补充资料（选填）</summary>
              <p class="hint">使用资料将切换至核对模式。生成科学章节时，文字会发给选定模型。每份最多 8 MiB，读取前 16000 字。仪器数据只在本机绘图。</p>
              <div class="form-grid">
              <label>参考规程<input type="file" id="protocol" accept=".pdf,.txt,.md,.docx"></label>
              <label>背景文献<input type="file" id="background" accept=".pdf,.txt,.md,.docx"></label>
              <label>仪器数据（首行标题，前两列数值）<input type="file" id="instrument" accept=".csv,.xlsx"></label>
              <label>模板文字与风格<input type="file" id="template" accept=".pdf,.txt,.md,.docx"></label>
              <label>实验者备注<input id="notes" maxlength="4000"></label></div>
            </details>
          </div>

          <div class="actions">
            <button class="primary" id="start" type="submit">开始完整流水线</button>
            <span class="hint" id="flow-hint">抽帧 → ASR → Timeline → 报告 → 证据核验</span>
          </div>
        </form>
      </div>
    </section>

    <section id="detail-view" class="card">
      <div class="card-head">
        <div><h2 id="detail-title">选择一个 Session</h2><div id="detail-meta" class="meta"></div></div>
        <span id="detail-state" class="pill">未选择</span>
      </div>
      <div class="card-body">
        <div id="detail-empty" class="empty">从左侧选择历史实验，或点击左上角“+ 新建”开始实验。</div>
        <div id="detail" class="hidden">
          <div id="stages" class="stages"></div>
          <div id="error" class="error hidden"></div>
          <div class="actions">
            <a id="review-link" class="secondary hidden" target="_blank">打开证据核验页</a>
            <button id="final-report-btn" class="secondary hidden" type="button" disabled title="请先在证据核验页点击“生成最终报告”">查看最终报告</button>
            <a id="report-link" class="secondary hidden" target="_blank">查看报告</a>
            <a id="timeline-link" class="secondary hidden" target="_blank">查看 Timeline</a>
            <button id="retry" class="secondary danger hidden" type="button">从失败阶段继续</button>
            <button id="delete-current" class="secondary danger hidden" type="button">删除此实验</button>
          </div>
          <h3>运行日志</h3>
          <pre id="log" class="log">暂无日志</pre>
        </div>
      </div>
    </section>
  </main>
</div>
<footer class="site"><div class="in"><span class="logo">LabScribe</span><span>模型输出仅为实验报告草稿，关键读数与结论必须经人工确认。</span></div></footer>

<dialog id="settings-dialog">
  <div class="sd-wrap">
    <nav class="sd-nav">
      <h2>Settings</h2>
      <button type="button" class="sd-tab" data-sd="general">通用设置</button>
      <button type="button" class="sd-tab on" data-sd="models">模型</button>
    </nav>
    <div class="sd-body">
      <div class="sd-top"><button id="close-settings" class="sd-close" type="button" aria-label="关闭">×</button></div>
      <div id="sd-models">
        <h3 class="sd-title">模型</h3>
        <p class="sd-sub">填入各提供商的 API 密钥即可使用其模型。</p>
        <div id="provider-cards" class="p-list"></div>
        <button id="btn-add-provider" class="add-provider" type="button">+ 添加模型提供商</button>
        <div id="provider-picker" class="picker hidden"></div>
      </div>
      <div id="sd-general" class="hidden">
        <h3 class="sd-title">通用设置</h3>
        <p class="sd-sub">管理本地凭据保存策略。</p>
        <div class="gen-card">
          <label class="check"><input id="remember-key" type="checkbox">在这台电脑上记住所有已保存的 API 密钥</label>
          <p class="hint" style="margin:8px 0 0">勾选后保存在 <code>userdata/settings.json</code> 中；取消勾选将在保存时清空磁盘上的密钥。分享文件夹前请先移除密钥或删除该文件。</p>
        </div>
      </div>
    </div>
  </div>
</dialog>

<script>
const stageNames={capture:'数据采集/抽帧',transcribe:'音频转写',timeline:'统一时间轴',report:'报告生成',review:'证据核验'};
const stateNames={draft:'草稿',pending:'等待',running:'运行中',success:'已完成',failed:'失败'};
const modeLabels={local:'本地抽帧',board:'RDK视频抽帧',board_live:'RDK实时摄像头',reuse:'复用采集'};
let current=null,currentStatus=null,draftId=null,refreshing=false,initialLoaded=false,viewMode='detail',lastSessions=[],inputMode='video',settingsCache=null,hasVideos=false;
let editingPid=null,draftModels=[],draftDefaultModel='',fetchedModels=null,pickerOpen=false;
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');

function notify(message,error=false){
  $('notice').textContent=message;
  $('notice').className='notice'+(error?' error':'');
  clearTimeout(notify.timer);
  notify.timer=setTimeout(()=>$('notice').classList.add('hidden'),6000);
}
async function api(path,options){
  const response=await fetch(path,options);
  const data=await response.json();
  if(!response.ok)throw new Error(data.error||`HTTP ${response.status}`);
  return data;
}
function pill(state){
  const el=document.createElement('span');
  el.className='pill '+state;
  el.textContent=stateNames[state]||state;
  return el;
}

// Per-experiment RDK convenience defaults from localStorage
function loadRdkDefaults(){
  const b=localStorage.getItem('labscribe:last_board')||'sunrise@10.42.0.111';
  const r=localStorage.getItem('labscribe:last_remote_dir')||'labscribe';
  $('rdk-board').value=b;$('vid-board').value=b;
  $('rdk-remote-dir').value=r;$('vid-remote-dir').value=r;
}
function saveRdkDefaults(b,r){
  if(b)localStorage.setItem('labscribe:last_board',b);
  if(r)localStorage.setItem('labscribe:last_remote_dir',r);
}
loadRdkDefaults();

function updateStartEnabled(){
  $('start').disabled=(inputMode==='video'&&!hasVideos);
}
function setInputMode(mode){
  inputMode=mode;
  $('tab-video').classList.toggle('on',mode==='video');
  $('tab-rdk').classList.toggle('on',mode==='rdk');
  $('panel-video').classList.toggle('hidden',mode!=='video');
  $('panel-rdk').classList.toggle('hidden',mode!=='rdk');
  $('source').required=(mode==='video');
  $('duration').required=(mode==='rdk');
  $('rdk-board').required=(mode==='rdk');
  $('rdk-remote-dir').required=(mode==='rdk');
  $('flow-hint').textContent=mode==='rdk'
    ?'RDK 实时采集回传 → 音频检查 → Timeline → 报告 → 证据核验'
    :'抽帧 → ASR → Timeline → 报告 → 证据核验';
  updateStartEnabled();
}
$('tab-video').onclick=()=>setInputMode('video');
$('tab-rdk').onclick=()=>setInputMode('rdk');
$('capture').onchange=()=>$('video-rdk-box').classList.toggle('hidden',$('capture').value!=='board');
$('dual-toggle').onchange=()=>{
  const on=$('dual-toggle').checked;
  $('dual-box').classList.toggle('hidden',!on);
  if(on&&$('report-mode').value!=='atomic_review'){
    $('report-mode').value='atomic_review';
    notify('双机位融合需要“原子事实与交互核验”模式，已自动切换。');
  }
};
function showCreateView(pushHash=true,draft=null){
  viewMode='new';
  current=draft?draft.session_id:null;
  currentStatus=draft||null;
  draftId=draft?draft.session_id:null;
  $('create-view').classList.remove('hidden');
  $('detail-view').classList.add('hidden');
  $('crumb-current').textContent=(draft&&draft.title)||'新建实验';
  $('title').value=(draft&&draft.title&&draft.title!=='未命名实验')?draft.title:'';
  if($('dual-toggle').checked){
    $('dual-toggle').checked=false;
    $('dual-box').classList.add('hidden');
  }
  renderSessions(lastSessions);
  const targetHash=draft?'#session='+encodeURIComponent(draft.session_id):'#new';
  if(pushHash&&location.hash!==targetHash)location.hash=targetHash;
  window.scrollTo({top:0,behavior:'smooth'});
  setTimeout(()=>$('title').focus(),120);
}
function showDetailView(){
  viewMode='detail';
  draftId=null;
  $('create-view').classList.add('hidden');
  $('detail-view').classList.remove('hidden');
}
async function createNewDraft(){
  const btn=$('new-session-btn');
  btn.disabled=true;
  try{
    const draft=await api('/api/sessions/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    lastSessions=[draft,...lastSessions.filter(s=>s.session_id!==draft.session_id)];
    showCreateView(true,draft);
  }catch(error){notify(error.message,true);}
  finally{btn.disabled=false;}
}
$('new-session-btn').onclick=createNewDraft;

async function loadVideos(selected=''){
  try{
    const prevA=selected||$('source').value;
    const prevB=$('source-b').value;
    const data=await api('/api/videos');
    hasVideos=data.videos.length>0;
    const fill=(sel,prev,placeholder)=>{
      sel.replaceChildren();
      if(!hasVideos){
        const o=document.createElement('option');o.value='';o.textContent=placeholder;sel.appendChild(o);return;
      }
      data.videos.forEach(v=>{
        const o=document.createElement('option');o.value=v.name;o.textContent=v.label;sel.appendChild(o);
      });
      if(prev&&data.videos.some(v=>v.name===prev))sel.value=prev;
    };
    fill($('source'),prevA,'请先导入一个实验视频');
    fill($('source-b'),prevB,'请先导入机位 B 视频');
    if(hasVideos&&data.videos.length>=2&&!prevB)$('source-b').selectedIndex=1;
    updateStartEnabled();
  }catch(error){notify(error.message,true);}
}

function populateRunProviders(selectedPid=''){
  if(!settingsCache)return;
  const sel=$('provider');
  const prev=selectedPid||sel.value||settingsCache.active_provider||'mock';
  sel.replaceChildren();
  const mock=document.createElement('option');mock.value='mock';mock.textContent='离线 Mock（无 API 费用）';sel.appendChild(mock);
  const enabled=settingsCache.enabled_providers||[];
  enabled.forEach(pid=>{
    const p=settingsCache.providers.find(x=>x.id===pid);if(!p)return;
    const prof=settingsCache.profiles[pid];
    const badge=!p.requires_key?'免 Key':(prof.has_key?'✓ 已配置':'未配 Key');
    const o=document.createElement('option');o.value=pid;o.textContent=`${p.name}（${badge}）`;sel.appendChild(o);
  });
  if([...sel.options].some(o=>o.value===prev))sel.value=prev;else sel.value='mock';
  populateRunModels();
}

function populateRunModels(){
  const sel=$('run-model');
  const pid=$('provider').value;
  sel.replaceChildren();
  if(!settingsCache||pid==='mock'){
    const o=document.createElement('option');o.value='';o.textContent='无需选择（离线模板）';sel.appendChild(o);
    sel.disabled=true;return;
  }
  const prof=settingsCache.profiles[pid];
  const models=(prof&&prof.models)||[];
  sel.disabled=false;
  if(!models.length){
    const o=document.createElement('option');o.value='';o.textContent='请先在设置中添加模型';sel.appendChild(o);
    return;
  }
  models.forEach(m=>{
    const o=document.createElement('option');
    o.value=m.id;
    o.textContent=m.name&&m.name!==m.id?`${m.name} (${m.id})`:m.id;
    sel.appendChild(o);
  });
  if(prof.model&&models.some(m=>m.id===prof.model))sel.value=prof.model;
}
$('provider').onchange=populateRunModels;

// Settings dialog (DeepSeek Harness style)
document.querySelectorAll('.sd-tab').forEach(btn=>{
  btn.onclick=()=>{
    document.querySelectorAll('.sd-tab').forEach(b=>b.classList.toggle('on',b===btn));
    $('sd-models').classList.toggle('hidden',btn.dataset.sd!=='models');
    $('sd-general').classList.toggle('hidden',btn.dataset.sd!=='general');
  };
});
$('remember-key').onchange=async()=>{
  try{
    settingsCache=await api('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({remember_api_key:$('remember-key').checked})});
    notify('已更新凭据保存策略。');
  }catch(e){notify(e.message,true);}
};

function startEdit(pid){
  const prof=settingsCache.profiles[pid];
  editingPid=pid;
  draftModels=(prof.models||[]).map(m=>({id:m.id,name:m.name||m.id}));
  draftDefaultModel=prof.model||(draftModels[0]?draftModels[0].id:'');
  fetchedModels=null;
  pickerOpen=false;
  renderProviderCards();
}

function renderModelRows(){
  const box=$('m-rows');if(!box)return;
  if(!draftModels.length){
    box.innerHTML='<div class="hint" style="padding:8px 0">暂无模型，请点击“+ 添加模型”或“获取模型列表”。</div>';
    return;
  }
  box.innerHTML=draftModels.map((m,i)=>`
    <div class="m-row" data-idx="${i}">
      <input type="radio" name="def-model" title="设为该厂商默认模型" ${draftDefaultModel===m.id?'checked':''} data-mdef="${i}">
      <input type="text" class="m-id" placeholder="模型 ID（如 deepseek-flash）" value="${esc(m.id)}" data-mid="${i}">
      <input type="text" class="m-disp" placeholder="显示名称（如 DeepSeek-V4.1-Flash）" value="${esc(m.name)}" data-mname="${i}">
      <button type="button" class="m-del" title="删除" data-mdel="${i}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/></svg></button>
    </div>`).join('');
  box.querySelectorAll('[data-mdef]').forEach(el=>el.onchange=()=>{
    const i=+el.dataset.mdef;if(draftModels[i])draftDefaultModel=draftModels[i].id;
  });
  box.querySelectorAll('[data-mid]').forEach(el=>el.oninput=()=>{
    const i=+el.dataset.mid;
    const wasDef=(draftDefaultModel===draftModels[i].id);
    draftModels[i].id=el.value;
    if(wasDef)draftDefaultModel=el.value;
  });
  box.querySelectorAll('[data-mname]').forEach(el=>el.oninput=()=>{
    const i=+el.dataset.mname;draftModels[i].name=el.value;
  });
  box.querySelectorAll('[data-mdel]').forEach(el=>el.onclick=()=>{
    const i=+el.dataset.mdel;
    const removed=draftModels.splice(i,1)[0];
    if(removed&&draftDefaultModel===removed.id)draftDefaultModel=draftModels[0]?draftModels[0].id:'';
    renderModelRows();
  });
}

function renderFetchedBox(){
  const box=$('fetch-box');if(!box)return;
  if(!fetchedModels){box.classList.add('hidden');box.innerHTML='';return;}
  box.classList.remove('hidden');
  const existing=new Set(draftModels.map(m=>m.id));
  box.innerHTML=`
    <div class="m-head">
      <b style="font-size:13px">从接口获取到 ${fetchedModels.total} 个模型${fetchedModels.total>fetchedModels.models.length?'（仅显示前 '+fetchedModels.models.length+' 个）':''}</b>
      <button type="button" class="secondary btn-sm" id="fetch-close">收起</button>
    </div>
    <input type="text" class="p-input" id="fetch-search" placeholder="搜索模型 ID…" style="margin-top:8px;padding:6px 10px;font-size:13px">
    <div class="fetch-list" id="fetch-list"></div>
    <div class="m-head" style="margin-top:6px">
      <label class="check" style="font-size:12px"><input type="checkbox" id="fetch-all">全选当前筛选</label>
      <button type="button" class="dark-btn btn-sm" id="fetch-add">添加到模型目录</button>
    </div>`;
  const drawList=()=>{
    const q=($('fetch-search').value||'').trim().toLowerCase();
    const filtered=fetchedModels.models.filter(m=>m.id.toLowerCase().includes(q));
    $('fetch-list').innerHTML=filtered.map(m=>`
      <label class="fetch-row">
        <input type="checkbox" class="f-chk" value="${esc(m.id)}" ${existing.has(m.id)?'checked':''}>
        <span>${esc(m.id)}</span>
        ${existing.has(m.id)?'<span class="hint" style="margin-left:auto">已在目录</span>':''}
      </label>`).join('')||'<div class="hint">无匹配模型</div>';
  };
  drawList();
  $('fetch-search').oninput=drawList;
  $('fetch-all').onchange=()=>{
    const v=$('fetch-all').checked;
    $('fetch-list').querySelectorAll('.f-chk').forEach(c=>c.checked=v);
  };
  $('fetch-close').onclick=()=>{fetchedModels=null;renderFetchedBox();};
  $('fetch-add').onclick=()=>{
    const picked=[...$('fetch-list').querySelectorAll('.f-chk:checked')].map(c=>c.value);
    let added=0;
    picked.forEach(id=>{
      if(!existing.has(id)){draftModels.push({id,name:id});existing.add(id);added++;}
    });
    if(!draftDefaultModel&&draftModels.length)draftDefaultModel=draftModels[0].id;
    fetchedModels=null;
    renderFetchedBox();
    renderModelRows();
    if(added)notify(`已添加 ${added} 个模型，点击“保存”生效。`);
  };
}

function renderProviderCards(){
  if(!settingsCache)return;
  const wrap=$('provider-cards');
  const enabled=settingsCache.enabled_providers||[];
  wrap.innerHTML=enabled.map(pid=>{
    const p=settingsCache.providers.find(x=>x.id===pid);if(!p)return '';
    const prof=settingsCache.profiles[pid];
    const isEdit=(editingPid===pid);
    const isActive=(settingsCache.active_provider===pid);
    let editor='';
    if(isEdit){
      const keyPh=prof.has_key?'留空使用已保存凭据':(p.requires_key?'请输入 API 密钥':'可选，留空默认使用 local');
      const keyHint=prof.has_key?`已保存凭据：${prof.key_hint}`:(p.requires_key?'尚未保存密钥':'本地/自定义服务通常免密钥');
      editor=`
      <div class="p-edit">
        <div class="p-edit-title">${esc(p.name)}<span>${esc(p.slug||p.id)}</span></div>
        <div>
          <label class="p-label" for="ed-key">API 密钥</label>
          <input id="ed-key" class="p-input" type="password" autocomplete="new-password" spellcheck="false" placeholder="${esc(keyPh)}">
          <div class="hint" style="margin-top:4px">${esc(keyHint)}</div>
        </div>
        <details class="p-custom" open>
          <summary>自定义设置</summary>
          <div style="margin-top:8px">
            <label class="p-label" for="ed-url">API 地址</label>
            <input id="ed-url" class="p-input" type="text" placeholder="${esc(p.default_base_url)}" value="${esc(prof.base_url||p.default_base_url)}">
            <div class="hint" style="margin-top:4px">请填写兼容 OpenAI Chat Completions 协议的 API 地址。</div>
          </div>
        </details>
        <div>
          <div class="m-head">
            <div><span class="p-label" style="margin:0">模型目录</span><div class="hint">圆点选中默认模型；左侧为模型 ID，右侧为显示名称。</div></div>
            <button type="button" class="secondary btn-sm" id="btn-fetch-models"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 12a9 9 0 1 1-2.64-6.36L21 8"/><polyline points="21 3 21 8 16 8"/></svg> 获取模型列表</button>
          </div>
          <div id="fetch-box" class="fetch-box hidden"></div>
          <div id="m-rows" class="m-rows"></div>
          <button type="button" class="secondary btn-sm" id="btn-add-model" style="margin-top:8px">+ 添加模型</button>
        </div>
        <div class="p-foot">
          <div class="p-foot-r">
            <label class="check" style="font-size:12px"><input type="checkbox" id="ed-active" ${isActive?'checked':''}>设为默认提供商</label>
            ${prof.has_key?'<button type="button" class="secondary btn-sm danger" id="btn-clear-key">清除密钥</button>':''}
            ${enabled.length>1?'<button type="button" class="secondary btn-sm danger" id="btn-remove-p">移除</button>':''}
          </div>
          <div class="p-foot-r">
            <button type="button" class="secondary btn-sm" id="btn-cancel-p">取消</button>
            <button type="button" class="dark-btn btn-sm" id="btn-save-p">保存</button>
          </div>
        </div>
      </div>`;
    }
    return `
    <div class="p-card">
      <div class="p-head">
        <div class="p-name">
          ${esc(p.name)}
          <span class="dot ${prof.configured?'on':''}" title="${prof.configured?'已就绪':'未配置密钥'}"></span>
          ${isActive?'<span class="p-badge">默认</span>':''}
        </div>
        <button type="button" class="secondary btn-sm" data-edit="${esc(pid)}">${isEdit?'收起':'编辑'}</button>
      </div>
      ${editor}
    </div>`;
  }).join('');

  wrap.querySelectorAll('[data-edit]').forEach(btn=>btn.onclick=()=>{
    const pid=btn.dataset.edit;
    if(editingPid===pid){editingPid=null;fetchedModels=null;renderProviderCards();}
    else startEdit(pid);
  });
  if(editingPid){
    renderModelRows();
    renderFetchedBox();
    $('btn-add-model').onclick=()=>{
      draftModels.push({id:'',name:''});
      renderModelRows();
      const inputs=$('m-rows').querySelectorAll('.m-id');
      if(inputs.length)inputs[inputs.length-1].focus();
    };
    $('btn-fetch-models').onclick=async()=>{
      const btn=$('btn-fetch-models');
      btn.disabled=true;btn.textContent='获取中…';
      try{
        const res=await api('/api/providers/models',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
          provider:editingPid,
          base_url:$('ed-url').value.trim(),
          api_key:$('ed-key').value.trim()
        })});
        fetchedModels=res;
        renderFetchedBox();
      }catch(e){alert(e.message);}finally{btn.disabled=false;btn.innerHTML='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 12a9 9 0 1 1-2.64-6.36L21 8"/><polyline points="21 3 21 8 16 8"/></svg> 获取模型列表';}
    };
    $('btn-cancel-p').onclick=()=>{editingPid=null;fetchedModels=null;renderProviderCards();};
    if($('btn-clear-key'))$('btn-clear-key').onclick=async()=>{
      if(!confirm('确定清除该提供商已保存的 API 密钥？'))return;
      settingsCache=await api('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({provider:editingPid,clear_api_key:true})});
      populateRunProviders();startEdit(editingPid);
    };
    if($('btn-remove-p'))$('btn-remove-p').onclick=async()=>{
      if(!confirm('确定移除该提供商及其已保存的密钥？'))return;
      settingsCache=await api('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({remove_provider:editingPid})});
      editingPid=null;fetchedModels=null;populateRunProviders();renderProviderCards();renderProviderPicker();
    };
    $('btn-save-p').onclick=async()=>{
      const cleaned=draftModels.map(m=>({id:m.id.trim(),name:(m.name||m.id).trim()})).filter(m=>m.id);
      const defModel=cleaned.some(m=>m.id===draftDefaultModel)?draftDefaultModel:(cleaned[0]?cleaned[0].id:'');
      const payload={
        provider:editingPid,
        set_active:$('ed-active').checked,
        base_url:$('ed-url').value.trim(),
        models:cleaned,
        model:defModel
      };
      if($('ed-key').value.trim())payload.api_key=$('ed-key').value.trim();
      try{
        const savedPid=editingPid;
        settingsCache=await api('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
        editingPid=null;fetchedModels=null;
        renderProviderCards();
        populateRunProviders(payload.set_active?savedPid:'');
        notify('模型商配置已保存。');
      }catch(e){alert(e.message);}
    };
  }
}

function renderProviderPicker(){
  const box=$('provider-picker');
  if(!pickerOpen||!settingsCache){box.classList.add('hidden');box.innerHTML='';return;}
  const enabled=new Set(settingsCache.enabled_providers||[]);
  const avail=settingsCache.providers.filter(p=>!enabled.has(p.id));
  if(!avail.length){
    box.classList.remove('hidden');
    box.innerHTML='<div class="hint">所有内置提供商均已添加。</div>';
    return;
  }
  box.classList.remove('hidden');
  box.innerHTML='<div class="hint">选择要添加的模型提供商：</div><div class="picker-grid">'+
    avail.map(p=>`<button type="button" class="picker-item" data-addp="${esc(p.id)}">${esc(p.name)}</button>`).join('')+'</div>';
  box.querySelectorAll('[data-addp]').forEach(btn=>btn.onclick=async()=>{
    const pid=btn.dataset.addp;
    settingsCache=await api('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({add_provider:pid})});
    pickerOpen=false;
    populateRunProviders();
    renderProviderPicker();
    startEdit(pid);
  });
}

$('btn-add-provider').onclick=()=>{pickerOpen=!pickerOpen;renderProviderPicker();};
$('open-settings').onclick=async()=>{
  await loadSettings(false);
  editingPid=null;fetchedModels=null;pickerOpen=false;
  renderProviderCards();renderProviderPicker();
  $('settings-dialog').showModal();
};
$('close-settings').onclick=()=>$('settings-dialog').close();

async function loadSettings(selectDefault=false){
  try{
    settingsCache=await api('/api/settings');
    $('remember-key').checked=settingsCache.remember_api_key;
    populateRunProviders(selectDefault?settingsCache.active_provider:'');
    return settingsCache;
  }catch(error){notify(error.message,true);return null;}
}

// Sessions
async function deleteSession(id,title){
  if(!confirm(`确定删除实验“${title||id}”及其所有文件吗？此操作不可撤销。`))return;
  try{
    await api('/api/sessions/'+encodeURIComponent(id),{method:'DELETE'});
    if(current===id){
      current=null;currentStatus=null;draftId=null;viewMode='detail';
      $('detail').classList.add('hidden');
      $('detail-empty').classList.remove('hidden');
      $('detail-title').textContent='选择一个 Session';
      $('detail-meta').replaceChildren();
      const sp=document.createElement('span');sp.id='detail-state';sp.className='pill';sp.textContent='未选择';
      $('detail-state').replaceWith(sp);
    }
    notify('实验已删除。');
    await refresh();
  }catch(error){notify(error.message,true);}
}

function renderSessions(items){
  const list=$('sessions');list.replaceChildren();
  if(!items.length){
    const empty=document.createElement('div');empty.className='empty';empty.textContent='暂无 Session，点击右上角“+ 新建”';list.appendChild(empty);return;
  }
  items.forEach(item=>{
    const wrap=document.createElement('div');
    wrap.className='session-wrap'+(item.session_id===current?' active':'');
    const button=document.createElement('button');button.type='button';button.className='session';
    const line=document.createElement('div');line.className='session-line';
    const title=document.createElement('strong');title.textContent=item.title||item.session_id;
    line.append(title,pill(item.state));
    const sub=document.createElement('small');
    sub.textContent=(modeLabels[item.capture_mode]||item.capture_mode||'')+(item.dual_camera?' · 双机位':'')+' · '+item.session_id;
    button.append(line,sub);
    button.onclick=()=>selectSession(item.session_id);
    wrap.appendChild(button);
    if(item.state!=='running'){
      const del=document.createElement('button');del.type='button';del.className='del-btn';del.title='删除此实验';del.textContent='删除';
      del.onclick=ev=>{ev.stopPropagation();deleteSession(item.session_id,item.title);};
      wrap.appendChild(del);
    }
    list.appendChild(wrap);
  });
}

function artifactLink(id,path){return `/sessions/${encodeURIComponent(id)}/files/${path.split('/').map(encodeURIComponent).join('/')}`;}
function setupLink(id,path,element,stageOverride){
  const stage=stageOverride||(path==='review.html'?'review':path.startsWith('report')?'report':'timeline');
  const available=currentStatus&&currentStatus.stages&&currentStatus.stages[stage]&&currentStatus.stages[stage].status==='success';
  $(element).classList.toggle('hidden',!available);
  $(element).href=artifactLink(id,path);
  return !!available;
}

function renderDetail(status){
  currentStatus=status;current=status.session_id;
  $('detail-empty').classList.add('hidden');
  $('detail').classList.remove('hidden');
  $('detail-title').textContent=status.title||status.session_id;
  $('crumb-current').textContent=status.title||status.session_id;
  const statePill=pill(status.state);statePill.id='detail-state';
  $('detail-state').replaceWith(statePill);
  const meta=$('detail-meta');meta.replaceChildren();
  [status.session_id,modeLabels[status.capture_mode]||status.capture_mode,status.dual_camera?'双机位':'',status.provider,status.model,status.report_mode].filter(Boolean).forEach(text=>{
    const span=document.createElement('span');span.textContent=text;meta.appendChild(span);
  });
  if(status.usage){
    const u=status.usage,span=document.createElement('span');
    span.textContent='调用 '+u.calls+' 次 · 失败 '+u.failed+' 次 · '+u.seconds+' 秒 · '+(u.tokens==null?'Token 未返回':u.tokens+' tokens（'+u.reported+' 次有统计）');meta.appendChild(span);
  }
  const stages=$('stages');stages.replaceChildren();
  Object.entries(stageNames).forEach(([key,label])=>{
    const data=(status.stages&&status.stages[key])||{status:'pending'};
    const card=document.createElement('div');card.className='stage '+data.status;
    const title=document.createElement('strong');title.textContent=label;
    const state=document.createElement('small');state.textContent=data.error||stateNames[data.status]||data.status;
    card.append(title,state);stages.appendChild(card);
  });
  $('error').classList.toggle('hidden',!status.error);
  $('error').textContent=status.error||'';
  const reviewReady=setupLink(status.session_id,'review.html','review-link','review');
  const finalBtn=$('final-report-btn');
  if(status.report_mode!=='atomic_review')finalBtn.style.display='none';else finalBtn.style.display='';
  finalBtn.classList.toggle('hidden',!reviewReady&&!status.has_final_report);
  finalBtn.disabled=!status.has_final_report;
  finalBtn.className=(status.has_final_report?'success-btn':'secondary')+(!reviewReady&&!status.has_final_report?' hidden':'');
  finalBtn.title=status.has_final_report?'打开已生成的最终报告':'请先在证据核验页点击“生成最终报告”';
  const reportPath=(status.artifacts&&status.artifacts.report)||'report/scientific.md';
  setupLink(status.session_id,reportPath,'report-link','report');
  $('report-link').textContent=reportPath==='lab_note.json'?'查看 Lab Note (JSON)':(status.report_mode==='atomic_review'?'查看实验草稿 (MD)':'查看科学报告');
  setupLink(status.session_id,'timeline.json','timeline-link','timeline');
  $('retry').classList.toggle('hidden',status.state!=='failed');
  $('delete-current').classList.toggle('hidden',status.state==='running');
}

$('final-report-btn').onclick=()=>{
  if(currentStatus&&currentStatus.has_final_report)window.open(artifactLink(currentStatus.session_id,'final_report.html'),'_blank');
};
$('delete-current').onclick=()=>{if(currentStatus)deleteSession(currentStatus.session_id,currentStatus.title);};

async function selectSession(id,pushHash=true){
  current=id;
  try{
    const status=await api('/api/sessions/'+encodeURIComponent(id));
    if(status.state==='draft'){
      showCreateView(pushHash,status);
      return;
    }
    showDetailView();
    renderSessions(lastSessions);
    if(pushHash&&location.hash!=='#session='+encodeURIComponent(id))location.hash='#session='+encodeURIComponent(id);
    window.scrollTo({top:0,behavior:'smooth'});
    renderDetail(status);await loadLog();
  }catch(error){notify(error.message,true);}
}
async function loadLog(){
  if(!current)return;
  const data=await api('/api/sessions/'+encodeURIComponent(current)+'/log');
  $('log').textContent=data.log||'暂无日志';
  $('log').scrollTop=$('log').scrollHeight;
}
async function refresh(){
  if(refreshing)return;refreshing=true;
  try{
    const data=await api('/api/sessions');
    lastSessions=data.sessions;
    renderSessions(data.sessions);
    if(!initialLoaded){
      initialLoaded=true;
      const h=location.hash;
      if(h==='#new'||!data.sessions.length){showCreateView(false,null);return;}
      const m=h.match(/^#session=(.+)$/);
      const targetId=m?decodeURIComponent(m[1]):data.sessions[0].session_id;
      const exists=data.sessions.some(s=>s.session_id===targetId);
      await selectSession(exists?targetId:data.sessions[0].session_id,false);
      return;
    }
    if(viewMode==='new'){
      if(draftId&&!data.sessions.some(s=>s.session_id===draftId)){
        draftId=null;current=null;
        if(data.sessions.length)await selectSession(data.sessions[0].session_id,true);
      }
      return;
    }
    if(current){
      if(!data.sessions.some(s=>s.session_id===current)){
        current=null;currentStatus=null;
        if(data.sessions.length)await selectSession(data.sessions[0].session_id,true);
        else showCreateView(true);
      }else{
        const status=await api('/api/sessions/'+encodeURIComponent(current));
        renderDetail(status);await loadLog();
      }
    }else if(data.sessions.length){
      await selectSession(data.sessions[0].session_id,false);
    }else{
      showCreateView(false);
    }
  }catch(error){notify(error.message,true);}finally{refreshing=false;}
}

const roles=['protocol','background','instrument','template'];
for(const id of [...roles,'notes'])$(id).onchange=()=>{$('report-mode').value='atomic_review'};
async function materials(){
 const out={notes:$('notes').value};
 for(const role of roles){
   const file=$(role).files[0];if(!file)continue;
   if(file.size>8*1024*1024)throw Error('单个附件最大 8 MiB');
   const data=await new Promise((resolve,reject)=>{
     const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);
     reader.onerror=()=>reject(reader.error);reader.readAsDataURL(file);
   });
   out[role]={name:file.name,data};
 }
 return out;
}
$('run-form').onsubmit=async event=>{
  event.preventDefault();$('start').disabled=true;
  try{
    const payload={
      title:$('title').value,
      operator:$('operator').value,
      provider:$('provider').value,
      model:$('run-model').value,
      max_images:Number($('budget').value),batch_size:Number($('batch').value),
      auto_sync:$('sync').checked,recheck_limit:Number($('again').value),
      materials:await materials(),
      report_mode:$('report-mode').value
    };
    if(draftId)payload.session_id=draftId;
    if(inputMode==='rdk'){
      payload.capture_mode='board_live';
      payload.board=$('rdk-board').value.trim();
      payload.remote_dir=$('rdk-remote-dir').value.trim();
      payload.board_config=$('board-config').value;
      payload.duration=Number($('duration').value);
      saveRdkDefaults(payload.board,payload.remote_dir);
    }else{
      payload.source=$('source').value;
      payload.capture_mode=$('capture').value;
      if(payload.capture_mode==='board'){
        payload.board=$('vid-board').value.trim();
        payload.remote_dir=$('vid-remote-dir').value.trim();
        saveRdkDefaults(payload.board,payload.remote_dir);
      }
      if($('dual-toggle').checked){
        payload.source_b=$('source-b').value;
        payload.offset_b=Number($('offset-b').value);
        payload.tolerance=Number($('tolerance').value);
      }
    }
    const result=await api('/api/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    viewMode='detail';
    current=result.session_id;
    for(const id of [...roles,'notes'])$(id).value='';
    showDetailView();
    location.hash='#session='+encodeURIComponent(current);
    notify(inputMode==='rdk'?'已向 RDK 发送实时采集任务。':'实验 Session 已创建，流水线开始运行。');
    await refresh();
  }catch(error){notify(error.message,true);}finally{updateStartEnabled();}
};

$('retry').onclick=async()=>{
  if(!current)return;$('retry').disabled=true;
  try{
    await api('/api/sessions/'+encodeURIComponent(current)+'/retry',{method:'POST'});
    notify('已从最近失败阶段继续。');await refresh();
  }catch(error){notify(error.message,true);}finally{$('retry').disabled=false;}
};

$('import-video').onclick=()=>$('video-file').click();
$('video-file').onchange=async()=>{
  const files=[...$('video-file').files];if(!files.length)return;
  $('import-video').disabled=true;
  let last='';
  try{
    for(let i=0;i<files.length;i++){
      const file=files[i];
      $('upload-status').textContent=`正在导入 (${i+1}/${files.length}) ${file.name}…`;
      const result=await api('/api/videos?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});
      last=result.name;
    }
    await loadVideos(last);
    $('upload-status').textContent=`已导入 ${files.length} 个视频`;
    notify(`视频导入完成（共 ${files.length} 个）。`);
  }catch(error){$('upload-status').textContent='导入失败';notify(error.message,true);}
  finally{$('import-video').disabled=false;$('video-file').value='';}
};

$('shutdown').onclick=async()=>{
  if(!confirm('确定退出 LabScribe 吗？未完成的 Session 可在下次启动后恢复。'))return;
  try{
    await api('/api/shutdown',{method:'POST'});
    document.body.innerHTML='<main style="max-width:640px;margin:15vh auto;padding:24px"><h1>LabScribe 已退出</h1><p>现在可以关闭此页面。</p></main>';
  }catch(error){notify(error.message,true);}
};

// Slide-out sidebar drawer (Science.org hamburger menu style)
function setDrawer(open){
  $('nav-drawer').classList.toggle('open',open);
  $('nav-backdrop').classList.toggle('open',open);
  $('menu-btn').classList.toggle('open',open);
  $('menu-btn').setAttribute('aria-expanded',open?'true':'false');
}
$('menu-btn').onclick=()=>setDrawer(!$('nav-drawer').classList.contains('open'));
$('nav-backdrop').onclick=()=>setDrawer(false);
document.addEventListener('keydown',ev=>{if(ev.key==='Escape')setDrawer(false);});
$('open-settings').addEventListener('click',()=>setDrawer(false),true);
$('shutdown').addEventListener('click',()=>setDrawer(false),true);
window.addEventListener('hashchange',()=>{
  const h=location.hash;
  if(h==='#new'){if(viewMode!=='new')showCreateView(false);}
  else{
    const m=h.match(/^#session=(.+)$/);
    if(m){const id=decodeURIComponent(m[1]);if(id!==current||viewMode!=='detail')selectSession(id,false);}
  }
});

setInputMode('video');
loadSettings(true);loadVideos();refresh();setInterval(refresh,2500);
</script>
</body></html>
"""
