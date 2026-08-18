# -*- coding: utf-8 -*-
"""
==============================================================================
make_projects_page.py —— 从 SQLite 渲染"HF 具身智能 Top10"展示网页
==============================================================================
【这个程序做什么】
  读取 snapshot.db 里 top10_projects 表【最新一天】的数据（Top10 + 备选 6），
  渲染成单个自包含 HTML 文件 output/projects.html（无外部依赖，离线可开）。

【数据流】
  optimal_pipeline.py（跑榜单）
    → build_projects_db.py（榜单+双链接 → SQLite top10_projects 表）
    → make_projects_page.py（SQLite → projects.html）   ← 本脚本

【网页包含】
  - Top10 大卡片：排名徽章、项目名、类别、描述、
    下载量 / likes / trending / 综合分四个指标、HF + GitHub 双链接按钮
  - 备选 6 小卡片（is_top10 = 0）
  - 口径脚注：分数公式与权重说明
==============================================================================
"""
import json, os, sqlite3, html

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根目录（本脚本在 tools/embodied/ 下）
OUTPUT = os.path.join(ROOT, "outputs", "embodied")
DB = os.path.join(ROOT, "data", "snapshot.db")

# 排名徽章配色（前 3 名金银铜，其余蓝色系渐变）
RANK_COLORS = [
    "linear-gradient(135deg,#f6d365,#fda085)",  # 1 金
    "linear-gradient(135deg,#e0e6ef,#b0b8c8)",  # 2 银
    "linear-gradient(135deg,#e8a87c,#c96f4a)",  # 3 铜
    "linear-gradient(135deg,#5b9df9,#3f6fe0)",  # 4+
]
RANK_COLORS += ["linear-gradient(135deg,#5b9df9,#3f6fe0)"] * 10


def fmt(n):
    """千分位格式化数字"""
    return f"{n:,}"


def esc(s):
    return html.escape(str(s or ""), quote=True)


def badge(rank, is_top10):
    c = RANK_COLORS[min(rank - 1, 13)] if is_top10 else "linear-gradient(135deg,#556,#3a3f4a)"
    label = rank if is_top10 else f"#{rank}"
    return f'<span class="rank" style="background:{c}">{label}</span>'


def metric(icon, value, label, sub=""):
    return f"""
      <div class="metric">
        <div class="m-icon">{icon}</div>
        <div class="m-body">
          <div class="m-value">{value}<span class="m-unit">{sub}</span></div>
          <div class="m-label">{label}</div>
        </div>
      </div>"""


def card(p, is_top10):
    gh = p["github_url"].strip()
    if gh:
        gh_html = f'<a class="btn gh" href="{esc(gh)}" target="_blank" rel="noopener">GitHub ↗</a>'
        gh_note = ""
    else:
        gh_html = '<span class="btn gh disabled">GitHub 未开源</span>'
        gh_note = f'<div class="gh-note">{esc(p["github_status_note"])}</div>'

    rank_badge = badge(p["rank"], is_top10)
    cls = "card top" if is_top10 else "card alt"
    tag = "TOP 10" if is_top10 else "备选"
    tag_cls = "tag-top" if is_top10 else "tag-alt"

    return f"""
    <div class="{cls}" data-rank="{p['rank']}">
      <div class="card-head">
        {rank_badge}
        <div class="head-main">
          <div class="name-row">
            <h3>{esc(p['project'])}</h3>
            <span class="{tag_cls}">{tag}</span>
          </div>
          <div class="cat">{esc(p['category'])}</div>
        </div>
        <div class="score">
          <div class="score-val">{p['score']:.1f}</div>
          <div class="score-label">综合分</div>
        </div>
      </div>
      <p class="desc">{esc(p['desc']) or '—'}</p>
      <div class="metrics">
        {metric("⬇", fmt(p['downloads']), "下载量")}
        {metric("♥", fmt(p['likes']), "Likes")}
        {metric("🔥", f"{p['trending']:.0f}", "Trending")}
        {metric("🧩", fmt(p['item_count']), "成员仓库")}
      </div>
      <div class="links">
        <a class="btn hf" href="{esc(p['hf_url'])}" target="_blank" rel="noopener">Hugging Face ↗</a>
        {gh_html}
      </div>
      {gh_note}
    </div>"""


def main():
    conn = sqlite3.connect(DB, timeout=10)
    cur = conn.cursor()
    date = cur.execute("SELECT MAX(date) FROM top10_projects").fetchone()[0]
    if not date:
        print("[x] top10_projects 表为空，请先运行 build_projects_db.py")
        return
    rows = cur.execute(
        """SELECT rank, project, category, hf_url, github_url, downloads, likes,
                  trending, score, item_count, item_ids, desc, is_top10
           FROM top10_projects WHERE date=? ORDER BY rank""", (date,)
    ).fetchall()
    conn.close()

    cols = ["rank", "project", "category", "hf_url", "github_url", "downloads",
            "likes", "trending", "score", "item_count", "item_ids", "desc", "is_top10"]
    projects = [dict(zip(cols, r)) for r in rows]
    # 无 GitHub 时的备注（按项目名补说明）
    notes = {
        "ACE-Data": "官方暂无公开代码仓库 · 项目主页 https://ace-data-engine.github.io/ACE-Data-0/ · 论文 arXiv:2607.28625",
        "prithivMLmods": "疑似 LLM/图像模型误入具身池，无开源仓库",
        "CMRobot": "未找到对应公开仓库",
        "haodongli": "未找到对应公开仓库",
        "RekaAI": "疑似非具身项目误入（通用 LLM 公司），无开源仓库",
    }
    for p in projects:
        p["github_status_note"] = notes.get(p["project"], "")

    top = [p for p in projects if p["is_top10"]]
    alts = [p for p in projects if not p["is_top10"]]

    top_cards = "\n".join(card(p, True) for p in top)
    alt_cards = "\n".join(card(p, False) for p in alts)

    # 快照联动：最新每日快照日期（体现"今日数据"）
    conn = sqlite3.connect(DB, timeout=10)
    snap_date = conn.execute("SELECT MAX(date) FROM snapshot").fetchone()[0]
    conn.close()

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>HuggingFace 具身智能 Top10 · {date}</title>
<style>
  :root {{
    --bg: #0d1117; --panel: #161b22; --panel2: #1c2330;
    --text: #e6edf3; --muted: #8b949e; --line: #2d333b;
    --hf: #ff9d00; --gh: #0f1011;
  }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    background: radial-gradient(1200px 600px at 20% -10%, #1a2332 0%, var(--bg) 55%);
    color: var(--text); min-height: 100vh; padding: 40px 20px 80px;
  }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  header {{ text-align:center; margin-bottom: 42px; }}
  .kicker {{ color: var(--hf); letter-spacing: 3px; font-size: 13px; font-weight: 600; text-transform: uppercase; }}
  h1 {{ font-size: 40px; margin: 10px 0 8px; background: linear-gradient(90deg,#fff,#ffd27a); -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent; }}
  .sub {{ color: var(--muted); font-size: 14px; }}
  .sub b {{ color: var(--text); }}
  .grid {{ display:flex; flex-direction:column; gap:18px; }}
  .card {{
    background: linear-gradient(180deg, var(--panel) 0%, #141a23 100%);
    border: 1px solid var(--line); border-radius: 16px; padding: 22px 26px;
    transition: transform .15s ease, border-color .15s ease;
    position: relative;
  }}
  .card:hover {{ transform: translateY(-2px); border-color: #3d4653; }}
  .card.top {{ border-left: 3px solid var(--hf); }}
  .card.alt {{ opacity: .88; }}
  .card-head {{ display:flex; align-items:center; gap:16px; }}
  .rank {{
    width: 46px; height: 46px; border-radius: 12px; flex-shrink:0;
    display:flex; align-items:center; justify-content:center;
    font-size: 20px; font-weight: 800; color: #0d1117;
    box-shadow: 0 4px 14px rgba(0,0,0,.35);
  }}
  .head-main {{ flex:1; min-width:0; }}
  .name-row {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; }}
  h3 {{ font-size: 21px; }}
  .cat {{ color: var(--muted); font-size: 13px; margin-top: 3px; }}
  .tag-top {{ background: rgba(255,157,0,.15); color: #ffc45e; font-size:11px; font-weight:700; padding:2px 9px; border-radius: 999px; letter-spacing:1px; }}
  .tag-alt {{ background: rgba(139,148,158,.15); color: var(--muted); font-size:11px; font-weight:700; padding:2px 9px; border-radius: 999px; }}
  .score {{ text-align:right; flex-shrink:0; }}
  .score-val {{ font-size: 30px; font-weight: 800; color: var(--hf); }}
  .score-label {{ font-size: 11px; color: var(--muted); }}
  .desc {{ color: #c9d1d9; font-size: 14px; line-height: 1.65; margin: 14px 0 16px; }}
  .metrics {{ display:grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 16px; }}
  .metric {{ display:flex; align-items:center; gap:10px; background: var(--panel2); border:1px solid var(--line); border-radius: 10px; padding: 9px 12px; }}
  .m-icon {{ font-size: 15px; }}
  .m-value {{ font-size: 16px; font-weight: 700; }}
  .m-unit {{ font-size: 11px; color: var(--muted); margin-left: 2px; }}
  .m-label {{ font-size: 11px; color: var(--muted); }}
  .links {{ display:flex; gap: 12px; }}
  .btn {{
    display:inline-flex; align-items:center; gap:6px; padding: 10px 20px;
    border-radius: 10px; font-size: 14px; font-weight: 700; text-decoration:none;
    transition: filter .15s ease, transform .1s ease;
  }}
  .btn:hover {{ filter: brightness(1.12); transform: translateY(-1px); }}
  .btn.hf {{ background: var(--hf); color: #0d1117; }}
  .btn.gh {{ background: var(--gh); color: #fff; border: 1px solid #3d4653; }}
  .btn.disabled {{ background: transparent; color: var(--muted); border: 1px dashed var(--line); cursor: default; }}
  .gh-note {{ margin-top: 10px; font-size: 12px; color: var(--muted); }}
  .section-title {{ display:flex; align-items:center; gap: 12px; margin: 40px 0 16px; }}
  .section-title h2 {{ font-size: 20px; }}
  .section-title .line {{ flex:1; height:1px; background: var(--line); }}
  .alt-grid {{ display:grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  @media (max-width: 760px) {{
    .metrics {{ grid-template-columns: repeat(2, 1fr); }}
    .alt-grid {{ grid-template-columns: 1fr; }}
    h1 {{ font-size: 30px; }}
  }}
  footer {{ margin-top: 50px; color: var(--muted); font-size: 12px; line-height: 1.9; text-align:center; }}
  footer .formula {{ background: var(--panel); border:1px solid var(--line); border-radius: 10px; padding: 14px 20px; text-align:left; display:inline-block; max-width: 760px; margin: 0 auto; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="kicker">Embodied AI on Hugging Face</div>
    <h1>HF 具身智能 Top 10</h1>
    <p class="sub">数据快照 <b>{esc(snap_date)}</b> · 榜单生成 <b>{esc(date)}</b> · 纯 HF 口径（无 GitHub★加权）</p>
  </header>

  <section>
    <div class="section-title"><h2>🏆 Top 10</h2><div class="line"></div></div>
    <div class="grid">
      {top_cards}
    </div>
  </section>

  <section>
    <div class="section-title"><h2>🗂 备选（第 11–16 名）</h2><div class="line"></div></div>
    <div class="alt-grid">
      {alt_cards}
    </div>
  </section>

  <footer>
    <div class="formula">
      <b>评分口径</b>：综合分 = 0.30·log(下载量) + 0.25·log(Likes) + 0.45·TrendingScore（min-max 归一化 ×100，trending 用原始值不取 log）。<br>
      GitHub 链接为人工核验的官方仓库（2026-08-18 逐条 API 校验）；HF 链接指向模型/数据集/集合页。ACE-Data 暂无公开代码仓库。
    </div>
  </footer>
</div>
</body>
</html>"""

    os.makedirs(OUTPUT, exist_ok=True)
    out = os.path.join(OUTPUT, "projects.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"saved -> {out}  ({len(page)/1024:.0f} KB, date={date})")


if __name__ == "__main__":
    main()
