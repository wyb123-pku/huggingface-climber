# -*- coding: utf-8 -*-
"""把 d3.min.js + pku_network_data.js 内嵌进自包含 HTML 网页"""
import json, os, sys

# 仓库根目录（本脚本位于 tools/pku/ 下）：D3 读 third-party/，数据读 data/（fetch_network.py 生成），网页写 outputs/pku/
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D3   = os.path.join(ROOT, "third-party", "d3.min.js")
DATA = os.path.join(ROOT, "data", "pku_network_data.js")
OUT  = os.path.join(ROOT, "outputs", "pku", "pku_network.html")

if not os.path.exists(DATA):
    sys.exit(f"[build_html] 缺少 {DATA}\n请先运行 python tools/pku/fetch_network.py 生成网络数据。")
if not os.path.exists(D3):
    sys.exit(f"[build_html] 缺少 {D3}（third-party/d3.min.js）")

d3js = open(D3, encoding="utf-8").read()
datajs = open(DATA, encoding="utf-8").read()
data = json.loads(datajs.split("window.PKU_NET = ", 1)[1].rsplit(";", 1)[0])

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>北大 HF 成员关注网络 · 严格 Top10</title>
<style>
  :root { --seed:#e03131; --nb:#1971c2; --bg:#f5f6f8; --card:#fff; --txt:#1a1a2e; --mut:#6b7280; --line:#e5e7eb; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family:"Segoe UI","Microsoft YaHei",system-ui,sans-serif; background:var(--bg); color:var(--txt); }
  .wrap { max-width:1240px; margin:0 auto; padding:24px 20px 60px; }
  header { display:flex; align-items:baseline; gap:14px; flex-wrap:wrap; margin-bottom:8px; }
  header h1 { font-size:24px; font-weight:700; letter-spacing:.3px; }
  header .sub { color:var(--mut); font-size:13px; }
  .stats { display:flex; gap:12px; flex-wrap:wrap; margin:16px 0 22px; }
  .stat { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 18px; min-width:120px; box-shadow:0 1px 3px rgba(0,0,0,.05); }
  .stat .k { font-size:12px; color:var(--mut); }
  .stat .v { font-size:22px; font-weight:700; margin-top:2px; }
  .cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:16px; margin-bottom:22px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:16px 18px; box-shadow:0 1px 3px rgba(0,0,0,.05); }
  .card h2 { font-size:15px; display:flex; align-items:center; gap:8px; margin-bottom:4px; }
  .card h2 .bar { width:5px; height:16px; border-radius:3px; display:inline-block; }
  .card .cap { font-size:12px; color:var(--mut); margin-bottom:10px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th { text-align:left; color:var(--mut); font-weight:600; padding:5px 6px; border-bottom:1px solid var(--line); }
  td { padding:5px 6px; border-bottom:1px dashed #f0f0f0; }
  tr:last-child td { border-bottom:none; }
  .rank { display:inline-flex; width:20px; height:20px; border-radius:6px; align-items:center; justify-content:center; font-size:11px; font-weight:700; background:#eef0f3; color:#555; }
  .rank.r1 { background:var(--seed); color:#fff; }
  .rank.r2 { background:#f08c00; color:#fff; }
  .rank.r3 { background:#f1c40f; color:#fff; }
  .seed-tag { display:inline-block; font-size:10px; padding:1px 6px; border-radius:8px; background:#ffe3e3; color:var(--seed); font-weight:600; margin-left:6px; vertical-align:1px; }
  .num { font-variant-numeric:tabular-nums; }
  .fig { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:12px 12px 6px; box-shadow:0 1px 3px rgba(0,0,0,.05); }
  .fig h2 { font-size:15px; padding:4px 8px 8px; display:flex; align-items:center; gap:8px; }
  .legend { display:flex; gap:16px; font-size:12px; color:var(--mut); padding:6px 10px 10px; flex-wrap:wrap; }
  .legend .dot { width:10px; height:10px; border-radius:50%; display:inline-block; margin-right:5px; vertical-align:-1px; }
  #net { width:100%; height:660px; display:block; }
  .tip { position:fixed; pointer-events:none; background:#111827; color:#fff; font-size:12px; padding:8px 12px; border-radius:8px; opacity:0; transition:opacity .12s; z-index:99; max-width:280px; line-height:1.5; box-shadow:0 4px 14px rgba(0,0,0,.25); }
  .tip b { color:#ffd8a8; }
  .foot { margin-top:20px; color:var(--mut); font-size:12px; line-height:1.9; background:#fff; border:1px solid var(--line); border-radius:12px; padding:14px 18px; }
  .foot code { background:#f3f4f6; padding:1px 5px; border-radius:4px; }
  .seed-row td { background:#fff5f5; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>北大 HuggingFace 成员关注网络</h1>
    <span class="sub">严格口径 Top10（当前在北大）· 数据抓取于 {ts}</span>
  </header>

  <div class="stats">
    <div class="stat"><div class="k">网络节点</div><div class="v" id="sN"></div></div>
    <div class="stat"><div class="k">关注关系（边）</div><div class="v" id="sE"></div></div>
    <div class="stat"><div class="k">种子用户（严格榜）</div><div class="v" id="sS"></div></div>
  </div>

  <div class="cards">
    <div class="card">
      <h2><span class="bar" style="background:#1971c2"></span>入度 Top · 被关注最多</h2>
      <div class="cap">入度 = 被关注次数：种子=粉丝数；邻居=被几个种子关注</div>
      <table><thead><tr><th>#</th><th>用户</th><th class="num">入度</th><th class="num">出度</th><th class="num">合计</th></tr></thead><tbody id="tIn"></tbody></table>
    </div>
    <div class="card">
      <h2><span class="bar" style="background:#f08c00"></span>出度 Top · 关注最多</h2>
      <div class="cap">出度 = 关注人数（仅种子已采集；邻居出度未知按 0）</div>
      <table><thead><tr><th>#</th><th>用户</th><th class="num">出度</th><th class="num">入度</th><th class="num">合计</th></tr></thead><tbody id="tOut"></tbody></table>
    </div>
    <div class="card">
      <h2><span class="bar" style="background:#e03131"></span>综合 Top · 入度+出度</h2>
      <div class="cap">网络活跃度综合排名（种子 + 邻居同台）</div>
      <table><thead><tr><th>#</th><th>用户</th><th class="num">入度</th><th class="num">出度</th><th class="num">合计</th></tr></thead><tbody id="tAll"></tbody></table>
    </div>
  </div>

  <div class="fig">
    <h2>关注网络图 <span style="font-size:12px;color:var(--mut);font-weight:400">（节点大小 ∝ 综合度，箭头指向被关注者；红色=严格榜种子，蓝色=邻居）</span></h2>
    <div class="legend">
      <span><span class="dot" style="background:var(--seed)"></span>严格榜种子（10 人）</span>
      <span><span class="dot" style="background:var(--nb)"></span>邻居（粉丝 / 被关注者）</span>
      <span><span class="dot" style="background:var(--nb);opacity:.25"></span>普通邻居</span>
      <span style="margin-left:auto">拖拽节点 · 滚轮缩放 · 悬停查看详情</span>
    </div>
    <svg id="net" viewBox="0 0 1200 660"></svg>
    <div class="legend">
      <span>🔴 深色圈 = 入度高（粉丝多）</span>
      <span>🟠 箭头 = 关注方向（A→B 表示 A 关注了 B）</span>
    </div>
  </div>

  <div class="foot">
    <b>统计口径：</b><br>
    1) 网络 = 10 个种子用户 + 全部被抓取的粉丝/被关注邻居（共 <span id="fN"></span> 节点 / <span id="fE"></span> 边）。<br>
    2) <b>入度</b>（被关注次数）：种子 = 其 HF 粉丝总数；邻居 = 被几个种子关注（0–10）。<br>
    3) <b>出度</b>（关注次数）：种子 = 其 HF 关注列表总数；邻居未采集其关注列表，按 0 计。<br>
    4) 榜单按降序取 Top10；种子行底色粉红标记。<br>
    5) 数据源：HF API（/users/{u}/following、/users/{u}/followers），抓取于 {ts}，存储于 <code>data/pku_network.db</code>（SQLite：nodes / edges 表）。
  </div>
</div>
<div class="tip" id="tip"></div>

<script>
/*__D3__*/
</script>
<script>
/*__DATA__*/
</script>
<script>
(function () {
  var D = window.PKU_NET;
  var SEEDS = D.seeds, N = D.nodes, E = D.edges;
  var by = {}; N.forEach(function (n) { by[n.user] = n; });
  var seedSet = {}; SEEDS.forEach(function (s) { seedSet[s] = true; });

  // ---- 统计卡 ----
  document.getElementById('sN').textContent = D.stats.nodes;
  document.getElementById('sE').textContent = D.stats.edges;
  document.getElementById('sS').textContent = SEEDS.length;
  document.getElementById('fN').textContent = D.stats.nodes;
  document.getElementById('fE').textContent = D.stats.edges;

  function esc(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function showName(u) { var n = by[u]; if (n && n.fullname) return esc(u) + ' <span style="color:var(--mut)">' + esc(n.fullname) + '</span>'; return esc(u); }
  function seedTag(u) { return seedSet[u] ? '<span class="seed-tag">种子</span>' : ''; }
  function rankCls(i) { return 'rank' + (i===0?' r1':(i===1?' r2':(i===2?' r3':''))); }

  function fill(id, list, key1, key2) {
    var rows = list.slice(0, 10).map(function (r, i) {
      var cls = seedSet[r.user] ? ' class="seed-row"' : '';
      return '<tr' + cls + '><td><span class="' + rankCls(i) + '">' + (i+1) + '</span></td>' +
        '<td>' + showName(r.user) + seedTag(r.user) + '</td>' +
        '<td class="num">' + r[key1] + '</td><td class="num">' + r[key2] + '</td><td class="num"><b>' + r.total + '</b></td></tr>';
    }).join('');
    document.getElementById(id).innerHTML = rows;
  }
  fill('tIn',  D.top_in,  'in',  'out');
  fill('tOut', D.top_out, 'out', 'in');
  fill('tAll', D.top_all, 'in',  'out');

  // ---- 力导向图 ----
  var svg = d3.select('#net');
  var W = 1200, H = 660;
  var g = svg.append('g');

  var r = function (n) { return n.is_seed ? 13 + Math.sqrt(n.total) * 1.2 : 3.5 + Math.sqrt(n.total) * 0.9; };
  var nbOpacity = function (n) { return n.is_seed ? 1 : (n.in_degree >= 2 ? 0.85 : 0.3); };

  svg.append('defs').append('marker')
    .attr('id', 'arrow').attr('viewBox', '0 -5 10 10').attr('refX', 9).attr('refY', 0)
    .attr('markerWidth', 5).attr('markerHeight', 5).attr('orient', 'auto')
    .append('path').attr('d', 'M0,-4L10,0L0,4').attr('fill', '#9aa3ad');

  var link = g.append('g').selectAll('line').data(E).enter().append('line')
    .attr('stroke', '#c3cad2').attr('stroke-opacity', function (d) {
      return seedSet[d.source.user] && seedSet[d.target.user] ? 0.9 : 0.45; })
    .attr('stroke-width', function (d) {
      return seedSet[d.source.user] && seedSet[d.target.user] ? 1.6 : 0.7; })
    .attr('marker-end', 'url(#arrow)');

  var node = g.append('g').selectAll('circle').data(N).enter().append('circle')
    .attr('r', r)
    .attr('fill', function (d) { return d.is_seed ? '#e03131' : '#1971c2'; })
    .attr('fill-opacity', nbOpacity)
    .attr('stroke', function (d) { return d.is_seed ? '#fff' : 'none'; })
    .attr('stroke-width', 2)
    .style('cursor', 'pointer');

  var label = g.append('g').selectAll('text').data(N.filter(function (d) {
    return d.is_seed || d.in_degree >= 2; })).enter().append('text')
    .attr('dx', function (d) { return r(d) + 5; }).attr('dy', 4)
    .attr('font-size', function (d) { return d.is_seed ? 12 : 10; })
    .attr('font-weight', function (d) { return d.is_seed ? 700 : 400; })
    .attr('fill', function (d) { return d.is_seed ? '#c2255c' : '#4d6a8f'; })
    .text(function (d) { return d.user; });

  var tip = d3.select('#tip');
  function showTip(d, ev) {
    tip.style('opacity', 1)
      .html('<b>' + esc(d.user) + '</b>' + (d.fullname ? '（' + esc(d.fullname) + '）' : '') +
        '<br>类型：' + (d.is_seed ? '种子 · 严格榜' : '邻居') +
        '<br>入度（被关注）：<b>' + d.in_degree + '</b>' +
        '<br>出度（关注）：<b>' + d.out_degree + '</b>' +
        '<br>综合：<b>' + d.total + '</b>');
    moveTip(ev);
  }
  function moveTip(ev) {
    tip.style('left', (ev.clientX + 14) + 'px').style('top', (ev.clientY - 10) + 'px');
  }
  node.on('mouseover', function (ev, d) { showTip(d, ev); })
      .on('mousemove', moveTip)
      .on('mouseout', function () { tip.style('opacity', 0); });

  var sim = d3.forceSimulation(N)
    .force('link', d3.forceLink(E).id(function (d) { return d.user; }).distance(55).strength(0.22))
    .force('charge', d3.forceManyBody().strength(-75))
    .force('center', d3.forceCenter(W / 2, H / 2))
    .force('collide', d3.forceCollide().radius(function (d) { return r(d) + 7; }))
    .on('tick', ticked);

  function ticked() {
    link.attr('x1', function (d) { return d.source.x; }).attr('y1', function (d) { return d.source.y; })
        .attr('x2', function (d) { return d.target.x; }).attr('y2', function (d) { return d.target.y; });
    node.attr('cx', function (d) { return d.x; }).attr('cy', function (d) { return d.y; });
    label.attr('x', function (d) { return d.x; }).attr('y', function (d) { return d.y; });
  }

  node.call(d3.drag()
    .on('start', function (ev, d) { if (!ev.active) sim.alphaTarget(0.25).restart(); d.fx = d.x; d.fy = d.y; })
    .on('drag', function (ev, d) { d.fx = ev.x; d.fy = ev.y; })
    .on('end', function (ev, d) { if (!ev.active) sim.alphaTarget(0); d.fx = null; d.fy = null; }));

  svg.call(d3.zoom().scaleExtent([0.3, 6]).on('zoom', function (ev) { g.attr('transform', ev.transform); }));
})();
</script>
</body>
</html>
"""

html = (HTML
        .replace("{ts}", data["generated"])
        .replace("/*__D3__*/", d3js)
        .replace("/*__DATA__*/", datajs))
open(OUT, "w", encoding="utf-8").write(html)
print("OK ->", OUT, os.path.getsize(OUT), "bytes")
