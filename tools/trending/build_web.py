# -*- coding: utf-8 -*-
"""从 SQLite 导出数据，生成静态展示网页 index.html"""
import json
import os
import sqlite3
import datetime

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根目录（本脚本在 tools/trending/ 下）
DB = os.path.join(BASE, "data", "hf_trending.db")

con = sqlite3.connect(DB)
rows = con.execute("SELECT date, type, rank, name, snapshot FROM trending ORDER BY date, type, rank").fetchall()
con.close()
n_rows = len(rows)
n_days = len({r[0] for r in rows})

dates = sorted({r[0] for r in rows})
data = []
idx = {d: i for i, d in enumerate(dates)}
for d in dates:
    data.append({"date": d, "model": [], "dataset": [], "space": []})
for date, typ, rank, name, snap in rows:
    data[idx[date]][typ].append({"rank": rank, "name": name, "snap": snap})

payload = json.dumps({"dates": dates, "days": data}, ensure_ascii=False)
today = datetime.date.today().isoformat()
top_n = max((len(day[t]) for day in data for t in ("model", "dataset", "space")), default=30)

html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>HuggingFace Trending · 每日榜单（Wayback Machine）</title>
<style>
  :root{--bg:#f6f7fb;--card:#fff;--border:#e5e7eb;--text:#1f2937;--muted:#6b7280;
        --accent:#ffab00;--model:#6366f1;--dataset:#10b981;--space:#f59e0b;}
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--text)}
  header{background:linear-gradient(135deg,#1e1e2e,#3b2d5e);color:#fff;padding:26px 20px 18px}
  .wrap{max-width:1180px;margin:0 auto}
  header h1{font-size:21px;display:flex;align-items:center;gap:10px}
  header h1 svg{width:30px;height:26px}
  header p{color:#c9c7e8;font-size:13px;margin-top:6px}
  header p a{color:#ffd166}
  .toolbar{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px;align-items:center}
  .tab{padding:6px 14px;border-radius:999px;background:rgba(255,255,255,.12);color:#fff;
       border:1px solid rgba(255,255,255,.25);cursor:pointer;font-size:13px;transition:.15s;user-select:none}
  .tab:hover{background:rgba(255,255,255,.25)}
  .tab.active{background:var(--accent);color:#1e1e2e;border-color:var(--accent);font-weight:700}
  .search{flex:1;min-width:180px;max-width:320px;padding:7px 14px;border-radius:999px;border:1px solid rgba(255,255,255,.3);
          background:rgba(255,255,255,.12);color:#fff;font-size:13px;outline:none}
  .search::placeholder{color:#b9b7dd}
  main{padding:22px 20px 60px}
  .snap-note{font-size:12px;color:var(--muted);margin:0 0 14px}
  .cols{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
  @media(max-width:900px){.cols{grid-template-columns:1fr}}
  .col h2{font-size:14px;margin-bottom:10px;display:flex;align-items:center;gap:7px}
  .dot{width:10px;height:10px;border-radius:50%}
  .col.models .dot{background:var(--model)} .col.datasets .dot{background:var(--dataset)} .col.spaces .dot{background:var(--space)}
  .col h2 small{color:var(--muted);font-weight:400}
  .card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:9px 12px;margin-bottom:8px;
        display:flex;gap:10px;align-items:center;transition:.15s}
  .card:hover{box-shadow:0 3px 14px rgba(0,0,0,.09);transform:translateY(-1px)}
  .rank{min-width:26px;height:24px;border-radius:7px;display:flex;align-items:center;justify-content:center;
        font-weight:700;font-size:12px;color:#fff}
  .models .rank{background:var(--model)} .datasets .rank{background:var(--dataset)} .spaces .rank{background:var(--space)}
  .card .info{flex:1;min-width:0}
  .card a{font-family:ui-monospace,Consolas,monospace;font-size:12.5px;color:var(--text);text-decoration:none;word-break:break-all}
  .card a:hover{color:#4f46e5}
  .chg{font-size:11px;margin-left:6px;font-weight:600}
  .up{color:#dc2626}.down{color:#16a34a}.new{color:#d97706}
  table{width:100%;border-collapse:collapse;background:var(--card);border-radius:12px;overflow:hidden;font-size:13px}
  th,td{padding:8px 12px;border-bottom:1px solid var(--border);text-align:left}
  th{background:#fafafa;font-size:12px;color:var(--muted)}
  tr:hover td{background:#f9fafb}
  td .pill{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:3px;background:#e5e7eb}
  td .pill.m{background:var(--model)} td .pill.d{background:var(--dataset)} td .pill.s{background:var(--space)}
  .nm{font-family:ui-monospace,Consolas,monospace;font-size:12.5px}
  .nm a:hover{color:#4f46e5}
  .heat{display:inline-flex;gap:2px}
  .heat b{width:14px;height:11px;border-radius:2px;background:#eceef3;font-size:9px;color:#fff;
          display:inline-flex;align-items:center;justify-content:center;font-weight:600}
  .heat b.m{background:var(--model)} .heat b.d{background:var(--dataset)} .heat b.s{background:var(--space)}
  .empty{padding:60px;text-align:center;color:var(--muted)}
  footer{text-align:center;color:var(--muted);font-size:12px;padding:18px}
</style>
</head>
<body>
<header><div class="wrap">
  <h1><svg viewBox="0 0 120 100" fill="#fff"><path d="M11.7 43.3l-11-23h13.6l5.9 13.3 5.8-13.3H44l-14.8 31.9v13.7H16.5V55.9L11.7 43.3z"/><path d="M46.4 65.5l15.7-28.8L46.9 8.6h8.7l8.1 14.6 1.2 2.5 1.1-2.5L74 8.6h8.7L67 36.7l15.6 28.8h-8.6l-8.9-17.1-8.9 17.1h-9.8z"/><path d="M100.8 50.7c3.4 0 5.9-2.6 5.9-6.5 0-3.7-2.7-6.5-5.9-6.5-3.4 0-5.9 2.8-5.9 6.5 0 3.9 2.5 6.5 5.9 6.5zM100.8 75.4c-2.2 0-3.8-1.5-3.8-3.9V56.7c1.2.5 2.5.8 3.8.8s2.6-.3 3.8-.8v14.8c0 2.4-1.6 3.9-3.8 3.9z"/></svg>
  HuggingFace Trending · 每日榜单</h1>
  <p>来源：<a href="https://web.archive.org" target="_blank">Wayback Machine</a> 快照 · huggingface.co/models、/datasets、/spaces 默认（trending）排序 · 每类每日最多 __TOPN__ 条（第二页 ?p=1 仅在有当天存档的日期补齐） · 存储：SQLite</p>
  <div class="toolbar">
    <div class="tab" data-view="summary">📊 周汇总</div>
    <span style="width:1px;height:20px;background:rgba(255,255,255,.25)"></span>
    <div id="dateTabs" style="display:flex;gap:8px;flex-wrap:wrap"></div>
    <input class="search" id="search" placeholder="搜索：qwen / minimax / gguf …">
  </div>
</div></header>
<main class="wrap"><div id="content"></div></main>
<footer>Generated on __TODAY__ · __NDAYS__ days × 3 types × Top__TOPN__ = __NROWS__ records · data/hf_trending.db</footer>
<script>
const RAW = __DATA__;
const TYPES = [["model","Models","m",""],["dataset","Datasets","d","datasets/"],["space","Spaces","s","spaces/"]];
const lastIdx = RAW.dates.length - 1;
let view = "day", cur = lastIdx, kw = "";

// 聚合：name -> {type, days:{date:rank}}
const agg = {};
RAW.days.forEach(day => TYPES.forEach(([t]) => day[t].forEach(it => {
  (agg[it.name] = agg[it.name] || {type:t, days:{}}).days[day.date] = it.rank;
})));

function nameMatch(n){ return !kw || n.toLowerCase().includes(kw); }

function chgBadge(name, type, date){
  const i = RAW.dates.indexOf(date);
  if(i <= 0) return "";
  const prev = RAW.days[i-1][type].find(x => x.name === name);
  if(!prev) return '<span class="chg new">NEW</span>';
  const d = prev.rank - agg[name].days[date];
  if(d > 0) return '<span class="chg up">▲'+d+'</span>';
  if(d < 0) return '<span class="chg down">▼'+(-d)+'</span>';
  return '<span class="chg" style="color:#9ca3af">＝</span>';
}

function renderTabs(){
  const box = document.getElementById("dateTabs");
  RAW.dates.forEach((d,i) => {
    const el = document.createElement("div");
    el.className = "tab"; el.dataset.i = i;
    el.textContent = d.slice(5).replace("-","/");
    el.onclick = () => { view="day"; cur=i; render(); };
    box.appendChild(el);
  });
  document.querySelector('[data-view="summary"]').onclick = () => { view="summary"; render(); };
  document.getElementById("search").addEventListener("input", e => { kw = e.target.value.trim().toLowerCase(); render(); });
}

function renderDay(){
  const day = RAW.days[cur];
  let html = '<div class="snap-note">📅 ' + day.date + ' 快照时间（UTC）— ' +
    TYPES.map(([t,l]) => l + '：' + (day[t][0] ? day[t][0].snap : "无")).join(" · ") +
    '　<a href="https://web.archive.org/web/' + (day.model[0]?day.model[0].snap.replace(/[^0-9]/g,"").slice(0,14):"") + '/https://huggingface.co/models" target="_blank" style="color:#6366f1">查看原快照 ↗</a></div>';
  html += '<div class="cols">';
  TYPES.forEach(([t,label,cls,path]) => {
    const items = day[t].filter(x => nameMatch(x.name));
    html += '<div class="col ' + cls + 's"><h2><span class="dot"></span>' + label +
            '<small>' + items.length + ' 条</small></h2>';
    if(!items.length){ html += '<div class="empty">无匹配</div>'; }
    items.forEach(it => {
      html += '<div class="card"><div class="rank">' + it.rank + '</div><div class="info">' +
        '<a href="https://huggingface.co/' + path + it.name + '" target="_blank">' + it.name + '</a>' +
        chgBadge(it.name, t, day.date) + '</div></div>';
    });
    html += '</div>';
  });
  return html + '</div>';
}

function renderSummary(){
  const entries = Object.entries(agg).filter(([n]) => nameMatch(n))
    .sort((a,b) => {
      const la = RAW.dates.filter(d => a[1].days[d]).length, lb = RAW.dates.filter(d => b[1].days[d]).length;
      return lb - la || (a[1].type==='model'?0:1) - (b[1].type==='model'?0:1);
    });
  let html = '<table><tr><th>名称</th><th>类型</th><th>上榜天数</th><th>最佳排名</th><th>每日排名热力（旧→新）</th></tr>';
  entries.forEach(([name, info]) => {
    const days = RAW.dates.filter(d => info.days[d]).length;
    const best = Math.min(...Object.values(info.days));
    const t = TYPES.find(x => x[0] === info.type);
    const heat = RAW.dates.map(d => info.days[d]
      ? '<b class="' + t[2] + '" title="' + d + ' #' + info.days[d] + '">' + (info.days[d] < 10 ? info.days[d] : "") + '</b>'
      : '<b style="background:#eceef3"></b>').join("");
    html += '<tr><td class="nm"><a href="https://huggingface.co/' + t[3] + name + '" target="_blank" style="color:var(--text);text-decoration:none">' + name + '</a></td>' +
      '<td><span class="pill ' + t[2] + '"></span>' + t[1] + '</td><td>' + days + ' / ' + RAW.dates.length + '</td><td>#' + best + '</td>' +
      '<td><span class="heat">' + heat + '</span></td></tr>';
  });
  return html + '</table>';
}

function render(){
  document.querySelectorAll(".tab").forEach(el => el.classList.remove("active"));
  if(view === "summary") document.querySelector('[data-view="summary"]').classList.add("active");
  else document.querySelector('[data-i="' + cur + '"]').classList.add("active");
  document.getElementById("content").innerHTML = view === "summary" ? renderSummary() : renderDay();
}

renderTabs();
render();
</script>
</body>
</html>
"""

html = html.replace("__DATA__", payload).replace("__TODAY__", today) \
           .replace("__NDAYS__", str(n_days)).replace("__NROWS__", str(n_rows)) \
           .replace("__TOPN__", str(top_n))
out = os.path.join(BASE, "outputs", "trending", "index.html")
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("written:", out, len(html), "bytes")
