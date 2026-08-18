# -*- coding: utf-8 -*-
"""生成可交互榜单页 output/leaderboard.html
数据来源：output/optimal_top10.json（纯 HF 口径排名与描述）+ snapshot.db（最新一日实时指标覆盖）
"""
import json, os, sqlite3, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根目录（本脚本在 tools/embodied/ 下）
OUT = os.path.join(ROOT, "outputs", "embodied")
DB = os.path.join(ROOT, "data", "snapshot.db")
TOP10_JSON = os.path.join(OUT, "optimal_top10.json")
HTML_OUT = os.path.join(OUT, "leaderboard.html")


def hf_id_of(url):
    rest = url.replace("https://huggingface.co/", "")
    if rest.startswith("datasets/"):
        return "dataset", rest[len("datasets/"):]
    if rest.startswith("spaces/"):
        return "space", rest[len("spaces/"):]
    return "model", rest


def load_data():
    d = json.load(open(TOP10_JSON, encoding="utf-8"))
    top10, alts = d["top10"], d.get("alternates", [])
    gen = d.get("generated_at", "")
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    snap_date, snap_map = "", {}
    if os.path.exists(DB):
        try:
            conn = sqlite3.connect(DB, timeout=10)
            row = conn.execute("SELECT MAX(date) FROM snapshot").fetchone()
            snap_date = row[0] or ""
            for it in conn.execute("SELECT item_type,id,downloads,likes,trending FROM snapshot WHERE date=?", (snap_date,)):
                snap_map[(it[0], it[1])] = (it[2], it[3], it[4])
            conn.close()
        except sqlite3.Error as e:
            print(f"  !! 快照库不可用（{str(e)[:60]}），回退到 optimal_top10.json 静态指标")
    for p in top10:
        t, rid = hf_id_of(p["hf_url"])
        if (t, rid) in snap_map:
            # 快照库是单 repo 口径，仅 trending 用它覆盖（当日热度信号）
            # downloads/likes 保留 optimal_top10.json 的归并聚合口径，避免数字跳动
            dl, lk, tr = snap_map[(t, rid)]
            p["trending"] = tr
    return {"top10": top10, "alternates": alts, "generated_at": gen,
            "snapshot_date": snap_date or today}


def fmt_num(n):
    n = int(n or 0)
    if n >= 100000000:
        return f"{n/100000000:.1f}亿"
    if n >= 10000:
        return f"{n/10000:.1f}万"
    if n >= 1000:
        return f"{n/1000:.1f}k"
    return str(n)


HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>HuggingFace 具身智能 Top10 热门榜单</title>
<style>
  :root{
    --bg:#f5f6f8; --card:#ffffff; --ink:#1a2233; --sub:#667085; --line:#e7e9ee;
    --brand:#ff9d00; --hf:#ffd21e; --hf-dark:#0f0e17; --gh:#24292f;
    --blue:#3b5bdb; --green:#0ca678; --chip:#eef1f6;
    --gold:#f59f00; --silver:#868e96; --bronze:#bf8f5f;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
       background:var(--bg);color:var(--ink);line-height:1.6;padding-bottom:60px}
  .wrap{max-width:1080px;margin:0 auto;padding:0 20px}
  header{background:linear-gradient(135deg,#0f0e17 0%,#232039 60%,#3a2f52 100%);color:#fff;
         padding:34px 0 28px;margin-bottom:26px}
  header .wrap{display:flex;flex-direction:column;gap:10px}
  .kicker{font-size:13px;letter-spacing:2px;color:#ffd21e;font-weight:600}
  h1{font-size:28px;font-weight:800;letter-spacing:.5px}
  .sub{font-size:14px;color:#c9c4d8}
  .meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:4px}
  .chip{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);
        color:#eae7f4;border-radius:999px;padding:3px 12px;font-size:12.5px}
  .toolbar{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:16px}
  .toolbar h2{font-size:18px}
  .sort{display:flex;gap:6px}
  .sort button{border:1px solid var(--line);background:var(--card);color:var(--sub);
       border-radius:999px;padding:5px 14px;font-size:13px;cursor:pointer;transition:.15s}
  .sort button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
  .row{background:var(--card);border:1px solid var(--line);border-radius:16px;
       padding:18px 20px;margin-bottom:12px;display:flex;gap:16px;align-items:flex-start;
       box-shadow:0 1px 2px rgba(16,24,40,.04);transition:.15s}
  .row:hover{box-shadow:0 6px 20px rgba(16,24,40,.08);transform:translateY(-1px)}
  .rank{flex:0 0 46px;height:46px;border-radius:12px;display:flex;align-items:center;justify-content:center;
        font-size:20px;font-weight:800;color:#fff}
  .rank.r1{background:linear-gradient(135deg,#f59f00,#f7c948)}
  .rank.r2{background:linear-gradient(135deg,#adb5bd,#ced4da);color:#495057}
  .rank.r3{background:linear-gradient(135deg,#c9803f,#d9a05f)}
  .rank.rn{background:#eef1f6;color:#55607a}
  .main{flex:1;min-width:0}
  .rowtop{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
  .name{font-size:17px;font-weight:800}
  .cat{font-size:12.5px;color:var(--sub)}
  .tags{display:flex;gap:6px;flex-wrap:wrap;margin:7px 0}
  .tag{background:var(--chip);color:#3f4a63;border-radius:6px;padding:2px 9px;font-size:12px}
  .desc{font-size:13.5px;color:#475069;margin-top:2px}
  .metrics{display:flex;gap:18px;flex:0 0 auto;align-items:center;margin-left:auto}
  .metric{text-align:center;min-width:64px}
  .metric .v{font-size:17px;font-weight:800;color:var(--ink)}
  .metric .k{font-size:11px;color:var(--sub);margin-top:1px}
  .metric .v.trend-hot{color:var(--green)}
  .links{display:flex;flex-direction:column;gap:6px;flex:0 0 auto;margin-left:14px}
  .btn{display:inline-flex;align-items:center;gap:6px;text-decoration:none;font-size:12.5px;font-weight:600;
       border-radius:8px;padding:6px 12px;transition:.15s;white-space:nowrap}
  .btn-hf{background:var(--hf);color:var(--hf-dark)}
  .btn-hf:hover{filter:brightness(.96)}
  .btn-gh{background:#f1f2f4;color:var(--gh);border:1px solid #d8dbe0}
  .btn-gh:hover{background:#e6e8ec}
  h2.sect{font-size:18px;margin:30px 0 12px}
  .altgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}
  .alt{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
  .alt .an{font-weight:700;font-size:14.5px}
  .alt .anote{font-size:12.5px;color:var(--sub);margin-top:3px}
  .alt .amet{font-size:12.5px;color:#3f4a63;margin-top:5px}
  .alt a{color:var(--blue);text-decoration:none;font-size:12.5px}
  details{margin-top:34px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 20px}
  summary{cursor:pointer;font-weight:700;font-size:15px;color:var(--ink)}
  details p,details li{font-size:13.5px;color:#475069;margin:6px 0}
  details ul{padding-left:20px}
  footer{text-align:center;color:#98a2b3;font-size:12.5px;margin-top:34px}
  @media(max-width:760px){
    .row{flex-wrap:wrap}
    .metrics{order:3;width:100%;justify-content:space-between;margin:4px 0 0 62px}
    .links{order:4;flex-direction:row;margin-left:62px;margin-top:2px}
  }
</style>
</head>
<body>
<header>
  <div class="wrap">
    <div class="kicker">HUGGINGFACE × EMBODIED AI</div>
    <h1>具身智能最热门 Top10 榜单</h1>
    <div class="sub">纯 HF 口径：trending 0.45 + 下载量 0.30 + Likes 0.25（无 GitHub★加权）</div>
    <div class="meta">
      <span class="chip">榜单生成 {generated}</span>
      <span class="chip">指标快照 {snap}</span>
      <span class="chip">候选池 6600+ 条目</span>
      <span class="chip">每日 SPN 存档 Wayback</span>
    </div>
  </div>
</header>
<div class="wrap">
  <div class="toolbar">
    <h2>🏆 热门项目</h2>
    <div class="sort">
      <button data-sort="rank" class="on">综合榜</button>
      <button data-sort="downloads">下载量</button>
      <button data-sort="trending">今日热度</button>
    </div>
  </div>
  <div id="list"></div>

  <h2 class="sect">备选（第 11–15 名附近）</h2>
  <div class="altgrid" id="alts"></div>

  <details>
    <summary>评选方法（点击展开）</summary>
    <p><b>候选池构建</b>：先圈池后过滤 —— 用 24 个"精确率经过实测"的标签（T1 高精确率 + T2 中精确率）增量抓取 HF models / datasets / spaces，按下载量每标签取前 200，合并候选池 6600+ 条（pool.json 增量缓存）。</p>
    <p><b>过滤漏斗</b>：竞争力过滤（下载量底线）→ 语义过滤（T1 标签直接收 / T2 标签查 pipeline_tag / 40 项非具身 pipeline_tag 黑名单剔除 LLM、图像模型误入）。</p>
    <p><b>同项目归并</b>：同一项目的多个 checkpoint（如 LeRobot 全家桶、GR00T 系列）按 org/前缀合并为一个条目，避免 Top10 被一家刷屏。</p>
    <p><b>综合分（纯 HF 口径）</b>：min-max 归一化后 `0.30·log(下载量) + 0.25·log(Likes) + 0.45·trendingScore`，其中 trending 权重最大 —— 因为它才是「当下有多火」的直接信号；累计下载只做辅助（2026 年 HF 调整过下载口径，绝对数不可跨期直比，只比相对走势）。GitHub★ 不参与评分，GitHub 链接仅作交付。</p>
    <p><b>历史热度</b>：通过 Wayback Sparkline/Timemap API 还原各项目历史快照，验证「火了多久、是否还在涨」。</p>
    <p><b>每日快照</b>：自 {snap} 起，每日定时抓取全候选池热度入 SQLite（snapshot.db），并把领域榜单页与 Top10 项目页 SPN 双写 Wayback，长期积累可复现的历史曲线。</p>
  </details>
  <footer>数据来源：HuggingFace API / Wayback Machine · 综合分排序仅代表领域内相对热度</footer>
</div>
<script>
const DATA = __DATA__;
function fmt(n){n=Math.round(n||0);if(n>=1e8)return (n/1e8).toFixed(1)+'亿';if(n>=1e4)return (n/1e4).toFixed(1)+'万';if(n>=1e3)return (n/1e3).toFixed(1)+'k';return String(n);}
const medal = r => r===1?'🥇':r===2?'🥈':r===3?'🥉':'';
function row(p, o){
  const rk = p.rank<=3 ? `rank r${p.rank}` : 'rank rn';
  const gh = p.github_url ? `<a class="btn btn-gh" target="_blank" rel="noopener" href="${p.github_url}">GitHub ↗</a>` : '';
  return `<div class="row" data-rank="${p.rank}" data-dl="${p.downloads}" data-tr="${p.trending}">
    <div class="${rk}">${medal(p.rank)||p.rank}</div>
    <div class="main">
      <div class="rowtop"><span class="name">${p.name}</span><span class="cat">${p.category}</span></div>
      <div class="tags">${(p.tags||[]).map(t=>`<span class="tag">${t}</span>`).join('')}</div>
      <div class="desc">${p.desc}</div>
    </div>
    <div class="metrics">
      <div class="metric"><div class="v">${fmt(p.downloads)}</div><div class="k">下载量</div></div>
      <div class="metric"><div class="v">${fmt(p.likes)}</div><div class="k">Likes</div></div>
      <div class="metric"><div class="v ${p.trending>0?'trend-hot':''}">${p.trending}</div><div class="k">Trending</div></div>
    </div>
    <div class="links">
      <a class="btn btn-hf" target="_blank" rel="noopener" href="${p.hf_url}">HuggingFace ↗</a>
      ${gh}
    </div>
  </div>`;
}
function render(sort){
  const list=[...DATA.top10];
  if(sort==='downloads') list.sort((a,b)=>b.downloads-a.downloads);
  else if(sort==='trending') list.sort((a,b)=>b.trending-a.trending);
  document.getElementById('list').innerHTML = list.map(p=>row(p)).join('');
}
document.querySelectorAll('.sort button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('.sort button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on'); render(b.dataset.sort);
});
document.getElementById('alts').innerHTML = DATA.alternates.map(a=>`
  <div class="alt"><div class="an">${a.name}</div>
  <div class="amet">下载 ${fmt(a.downloads)} · Likes ${fmt(a.likes)}</div>
  <div class="anote">${a.desc||''}</div>
  ${a.hf_url?`<a target="_blank" rel="noopener" href="${a.hf_url}">HuggingFace ↗</a>`:''}
  </div>`).join('');
render('rank');
</script>
</body>
</html>
"""


def main():
    d = load_data()
    html = HTML.replace("{generated}", d["generated_at"]) \
               .replace("{snap}", d["snapshot_date"]) \
               .replace("__DATA__", json.dumps(d, ensure_ascii=False))
    with open(HTML_OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"leaderboard.html 已生成（快照日 {d['snapshot_date']}）")


if __name__ == "__main__":
    main()
