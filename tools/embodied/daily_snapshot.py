# -*- coding: utf-8 -*-
"""每日快照：抓取具身候选池热度 → 入 SQLite(snapshot.db) + SPN 双写 Wayback 存档

设计口径（与 fetch_pool.py 一致）：
- 候选池 = HF 标签并集(robotics/lerobot/VLA/imitation-learning) + 三板块总榜 trending 补漏
- 每日一条 (date, item_type, id) 记录 downloads/likes/trendingScore
- 同时把 3 个领域榜单页 + Top10 项目页 SPN 存档到 web.archive.org，从今天起逐日积累
  （SPN GET 编码方式：目标 URL 整体编码但保留 :// 与 /，即 urllib.parse.quote(url, safe=":/")）
"""
import json, os, sqlite3, time, urllib, urllib.request, urllib.parse, datetime

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根目录（本脚本在 tools/embodied/ 下）
DB = os.path.join(ROOT, "data", "snapshot.db")            # 生成数据，不入库（.gitignore）
OUT = os.path.join(ROOT, "outputs", "embodied")           # 展示成品目录
TOP10_JSON = os.path.join(OUT, "optimal_top10.json")  # 纯 HF 口径的每日榜单（旧 top10.json 已归档）
DATE = datetime.datetime.now().strftime("%Y-%m-%d")

SPN_PAGES = [
    "https://huggingface.co/models?pipeline_tag=robotics&sort=trendingScore",
    "https://huggingface.co/spaces?filter=robotics&sort=trendingScore",
    "https://huggingface.co/datasets?filter=robotics&sort=trendingScore",
]


def fetch(url, retries=2, timeout=60):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=timeout))
        except Exception as e:
            if i == retries - 1:
                print(f"  !! FAIL {url[:100]} -> {str(e)[:80]}")
                return None
            time.sleep(2 + i * 2)


def hf(endpoint, params, label, limit_override=None):
    if limit_override:
        params = dict(params, limit=limit_override)
    qs = urllib.parse.urlencode(params)
    d = fetch(f"https://huggingface.co/api/{endpoint}?{qs}")
    if d is None:
        return []
    print(f"  {label:44s} -> {len(d)}")
    return d


def norm_row(item_type, it):
    tags = it.get("tags") or []
    if isinstance(tags, list):
        tags = json.dumps(tags, ensure_ascii=False)
    return (
        DATE, item_type, it["id"],
        it.get("id", ""),
        int(it.get("downloads", 0) or 0),
        int(it.get("likes", 0) or 0),
        float(it.get("trendingScore", 0) or 0),
        it.get("pipeline_tag") or "",
        tags,
        f"https://huggingface.co/{it['id']}",
    )


def collect_pool():
    """抓取当日候选池热度（约 10 次 API 调用）"""
    rows = []

    print("== models ==")
    for d in hf("models", {"pipeline_tag": "robotics", "sort": "downloads", "direction": "-1"}, "robotics x downloads x1000", 1000) or []:
        rows.append(norm_row("model", d))
    for d in hf("models", {"pipeline_tag": "robotics", "sort": "trendingScore", "direction": "-1"}, "robotics x trending x200", 200) or []:
        rows.append(norm_row("model", d))
    for d in hf("models", {"filter": "lerobot", "sort": "downloads", "direction": "-1"}, "filter=lerobot x1000", 1000) or []:
        rows.append(norm_row("model", d))
    for d in hf("models", {"filter": "vision-language-action", "sort": "downloads", "direction": "-1"}, "filter=vision-language-action x1000", 1000) or []:
        rows.append(norm_row("model", d))
    for d in hf("models", {"filter": "imitation-learning", "sort": "downloads", "direction": "-1"}, "filter=imitation-learning x1000", 1000) or []:
        rows.append(norm_row("model", d))
    for d in hf("models", {"sort": "trendingScore", "direction": "-1"}, "总榜 models trending x500", 500) or []:
        rows.append(norm_row("model", d))
    time.sleep(0.5)

    print("== spaces ==")
    for d in hf("spaces", {"filter": "robotics", "sort": "downloads", "direction": "-1"}, "spaces filter=robotics x500", 500) or []:
        rows.append(norm_row("space", d))
    for d in hf("spaces", {"sort": "trendingScore", "direction": "-1"}, "总榜 spaces trending x300", 300) or []:
        rows.append(norm_row("space", d))
    time.sleep(0.5)

    print("== datasets ==")
    for d in hf("datasets", {"filter": "robotics", "sort": "downloads", "direction": "-1"}, "datasets filter=robotics x1000", 1000) or []:
        rows.append(norm_row("dataset", d))
    for d in hf("datasets", {"filter": "lerobot", "sort": "downloads", "direction": "-1"}, "datasets filter=lerobot x500", 500) or []:
        rows.append(norm_row("dataset", d))
    for d in hf("datasets", {"sort": "trendingScore", "direction": "-1"}, "总榜 datasets trending x300", 300) or []:
        rows.append(norm_row("dataset", d))

    # 去重（同一 (type,id) 取 downloads/likes/trending 最大）
    dedup = {}
    for r in rows:
        key = (r[0], r[1], r[2])
        cur = dedup.get(key)
        if cur is None:
            dedup[key] = list(r)
        else:
            for idx in (4, 5):
                cur[idx] = max(cur[idx], r[idx])
            cur[6] = max(cur[6], r[6])
            if not cur[7] and r[7]:
                cur[7] = r[7]
            if not cur[8] and r[8]:
                cur[8] = r[8]
    return list(dedup.values())


def spn_save(target, timeout=60):
    """SPN 存档目标页面，返回 (status, detail)"""
    q = urllib.parse.quote(target, safe=":/")
    url = "https://web.archive.org/save/" + q
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://web.archive.org/",
    })
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        status = "ok" if resp.status == 200 else f"http{resp.status}"
        return status, resp.geturl()[:120]
    except Exception as e:
        return "err", str(e)[:120]


def main():
    print(f"== 每日快照 {DATE} ==")
    rows = collect_pool()
    print(f"\n== 去重后条目: {len(rows)} ==")

    # --- 入 SQLite ---
    conn = sqlite3.connect(DB)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS snapshot (
      date TEXT, item_type TEXT, id TEXT, name TEXT,
      downloads INTEGER, likes INTEGER, trending REAL,
      pipeline_tag TEXT, tags TEXT, url TEXT,
      PRIMARY KEY (date, item_type, id)
    );
    CREATE TABLE IF NOT EXISTS top10_daily (
      date TEXT, rank INTEGER, project TEXT, hf_id TEXT, item_type TEXT,
      downloads INTEGER, likes INTEGER, trending REAL,
      github_stars INTEGER,  -- 历史字段：08-17 起已弃用（纯 HF 口径），写入恒为 0
      PRIMARY KEY (date, rank)
    );
    CREATE TABLE IF NOT EXISTS spn_log (
      date TEXT, target TEXT, status TEXT, detail TEXT
    );
    """)
    conn.executemany("INSERT OR REPLACE INTO snapshot VALUES (?,?,?,?,?,?,?,?,?,?)", rows)

    # --- Top10 当日指标 ---
    if os.path.exists(TOP10_JSON):
        t10 = json.load(open(TOP10_JSON, encoding="utf-8"))["top10"]
        for p in t10:
            hf_url = p["hf_url"]
            rest = hf_url.replace("https://huggingface.co/", "")
            if rest.startswith("datasets/"):
                item_type, rid = "dataset", rest[len("datasets/"):]
            elif rest.startswith("spaces/"):
                item_type, rid = "space", rest[len("spaces/"):]
            else:
                item_type, rid = "model", rest
            r = conn.execute(
                "SELECT downloads,likes,trending FROM snapshot WHERE item_type=? AND id=? ORDER BY date DESC LIMIT 1",
                (item_type, rid)).fetchone()
            dl, lk, tr = (r if r else (p["downloads"], p["likes"], p["trending"]))
            conn.execute("INSERT OR REPLACE INTO top10_daily VALUES (?,?,?,?,?,?,?,?,?)",
                         (DATE, p["rank"], p["name"], rid, item_type, dl, lk, tr, p.get("github_stars", 0)))

    # --- SPN 双写 Wayback ---
    print("\n== SPN 存档 Wayback ==")
    targets = list(SPN_PAGES)
    if os.path.exists(TOP10_JSON):
        targets += [p["hf_url"] for p in json.load(open(TOP10_JSON, encoding="utf-8"))["top10"]]
    for t in targets:
        status, detail = spn_save(t)
        print(f"  [{status:4s}] {t[:80]}")
        conn.execute("INSERT INTO spn_log VALUES (?,?,?,?)", (DATE, t, status, detail))
        time.sleep(0.5)

    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM snapshot WHERE date=?", (DATE,)).fetchone()[0]
    t10n = conn.execute("SELECT COUNT(*) FROM top10_daily WHERE date=?", (DATE,)).fetchone()[0]
    spnn = conn.execute("SELECT COUNT(*) FROM spn_log WHERE date=?", (DATE,)).fetchone()[0]
    conn.close()
    print(f"\n== 完成: snapshot {n} 条, top10_daily {t10n} 条, spn_log {spnn} 条 ==")


if __name__ == "__main__":
    main()
