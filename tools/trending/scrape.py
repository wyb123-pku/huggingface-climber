# -*- coding: utf-8 -*-
"""
HuggingFace Trending 抓取器（参数化版）
==========================================
换日期范围照样跑：自动查 Wayback CDX、自动选每天每类最近快照、缺失补邻日。

用法：
    python scrape.py                         # 默认抓最近 8 天
    python scrape.py --days 14                # 抓最近 14 天
    python scrape.py --from 2026-08-01 --to 2026-08-10
    python scrape.py --types model,space      # 只抓 model 和 space

产出：data/hf_trending.db（表 trending: date/type/rank/name/snapshot）
      data/meta.json（每天每类实际快照时间，便于核对）
依赖：仅 Python 标准库（urllib / sqlite3 / re / json）
"""
import argparse
import datetime as dt
import html as htmllib
import json
import os
import re
import sqlite3
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根目录（本脚本在 tools/trending/ 下）
CACHE = os.path.join(BASE, "data", "cache")
DB = os.path.join(BASE, "data", "hf_trending.db")  # 可被 --db 覆盖

TYPES = ["model", "dataset", "space"]
PATH_MAP = {"model": "models", "dataset": "datasets", "space": "spaces"}
# 第二页 URL（HF 分页从 0 开始：p=1 即第 2 页，对应 rank 31-60）
P2_SUFFIX = {"model": "models?p=1&sort=trending",
             "dataset": "datasets?p=1&sort=trending",
             "space": "spaces?p=1"}
BLACKLIST = {"join/discord", "inference/models", "settings/hardware", "front/assets"}
LINK_RE = re.compile(r'href="[^"]*huggingface\.co/([A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+)"')
UA = {"User-Agent": "Mozilla/5.0 (WaybackTrendingScraper)"}


# ---------------- 日期工具 ----------------
def date_range(from_s, to_s, days):
    """解析日期列表"""
    today = dt.date.today()
    if from_s and to_s:
        start = dt.date.fromisoformat(from_s)
        end = dt.date.fromisoformat(to_s)
    else:
        n = days or 8
        end = today
        start = end - dt.timedelta(days=n - 1)
    dates = []
    d = start
    while d <= end:
        dates.append(d.isoformat())
        d += dt.timedelta(days=1)
    return dates


def to_ts(date_s):
    return date_s.replace("-", "")


def from_ts(ts):
    return f"{ts[:4]}-{ts[4:6]}-{ts[6:8]} {ts[8:10]}:{ts[10:12]} UTC"


# ---------------- CDX 快照查询 ----------------
def cdx_snapshots(suffix, start, end):
    """一次性查 [start-7, end+7] 内该 URL 的所有快照，返回 timestamp 列表"""
    pad = dt.timedelta(days=7)
    frm = (dt.date.fromisoformat(start) - pad).strftime("%Y%m%d")
    to = (dt.date.fromisoformat(end) + pad).strftime("%Y%m%d")
    enc = urllib.parse.quote(suffix, safe="")  # ? & = 全部编码，防 CDX 参数歧义
    url = (f"http://web.archive.org/cdx/search/cdx?url=huggingface.co/{enc}"
           f"&from={frm}&to={to}&output=json&filter=statuscode:200"
           f"&collapse=timestamp:8&limit=500")
    # CDX 是慢服务且不稳定：最多重试 3 次，超时放宽到 120s
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            rows = json.loads(urllib.request.urlopen(req, timeout=120).read().decode())
            return [r[1] for r in rows[1:]] if len(rows) > 1 else []
        except Exception as e:
            if attempt == 2:
                print("CDX FAIL (3次重试后)", suffix, e)
                return []
            print(f"CDX retry {attempt + 1}/3", suffix, e)
    return []


def nearest_ts(snapshots, target_date):
    """从 snapshots 里选距离 target_date 最近的时间戳"""
    if not snapshots:
        return None
    target = int(to_ts(target_date))  # YYYYMMDD
    best, best_d = None, 1e12
    for ts in snapshots:
        d = abs(int(ts[:8]) - target)
        # 偏好当天及之前（略优于之后），同距离取之前
        if int(ts[:8]) > target:
            d += 0.4  # 轻微惩罚"未来"快照
        if d < best_d:
            best, best_d = ts, d
    return best


# ---------------- 下载与解析 ----------------
def fetch_html(suffix, ts):
    safe = re.sub(r"[^\w]", "_", suffix)  # ? & = 不能出现在 Windows 文件名
    path = os.path.join(CACHE, f"{safe}_{ts}.html")
    if not (os.path.exists(path) and os.path.getsize(path) > 50000):
        url = f"https://web.archive.org/web/{ts}/https://huggingface.co/{suffix}"
        req = urllib.request.Request(url, headers=UA)
        data = urllib.request.urlopen(req, timeout=180).read().decode("utf-8", "ignore")
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()


def parse_list(page, typ):
    """按文档顺序返回仓库名列表（每页约 30 条）"""
    suffix = PATH_MAP[typ]
    if typ == "model":
        blocks = re.split(r'<article[^>]*class="[^"]*overview-card-wrapper[^"]*"', page, flags=re.I)[1:]
        names = []
        for b in blocks:
            m = LINK_RE.search(b)
            if m and m.group(1) not in BLACKLIST:
                names.append(htmllib.unescape(m.group(1)))
        if len(names) < 5:  # 结构变化时的兜底
            seen, names = set(), []
            for m in LINK_RE.finditer(page):
                n = htmllib.unescape(m.group(1))
                if n not in BLACKLIST and n not in seen:
                    seen.add(n); names.append(n)
        return names
    else:
        prefix = suffix + "/"
        pat = re.compile(r'href="[^"]*huggingface\.co/' + prefix + r'([A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+)"')
        seen, names = set(), []
        for m in pat.finditer(page):
            n = htmllib.unescape(m.group(1))
            if n not in seen:
                seen.add(n); names.append(n)
        return names


# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser(description="抓取 HuggingFace Trending（Wayback Machine，参数化）")
    ap.add_argument("--from", dest="frm", help="起始日期 YYYY-MM-DD")
    ap.add_argument("--to", help="结束日期 YYYY-MM-DD")
    ap.add_argument("--days", type=int, default=8, help="抓最近 N 天（默认 8，与 --from/--to 二选一）")
    ap.add_argument("--types", default="model,dataset,space", help="类型逗号分隔")
    ap.add_argument("--db", default=DB, help="SQLite 输出路径")
    args = ap.parse_args()
    db_path = args.db

    dates = date_range(args.frm, args.to, args.days)
    types = [t.strip() for t in args.types.split(",") if t.strip() in TYPES]
    print(f"目标 {len(dates)} 天 × {len(types)} 类 = {len(dates) * len(types)} 个榜单页")

    os.makedirs(CACHE, exist_ok=True)
    # 每类一次性查 CDX，本地挑每天最近快照（第一页）；第二页仅取当天精确存档
    snap_pool = {}
    snap_pool_p2 = {}
    for t in types:
        snap_pool[t] = cdx_snapshots(PATH_MAP[t], dates[0], dates[-1])
        print(f"[CDX] {PATH_MAP[t]}: {len(snap_pool[t])} 个快照可用")
        snap_pool_p2[t] = cdx_snapshots(P2_SUFFIX[t], dates[0], dates[-1])
        print(f"[CDX] {PATH_MAP[t]}?p=1 (第2页): {len(snap_pool_p2[t])} 个快照可用")

    con = sqlite3.connect(db_path)
    con.execute("""CREATE TABLE IF NOT EXISTS trending (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL, type TEXT NOT NULL, rank INTEGER NOT NULL,
        name TEXT NOT NULL, snapshot TEXT,
        UNIQUE(date, type, rank)
    )""")
    con.execute("DELETE FROM trending")
    meta = {}
    for date in dates:
        for t in types:
            # ---- 第一页（rank 1-30）：主榜失败不阻断第二页 ----
            ts = nearest_ts(snap_pool[t], date)
            if ts:
                try:
                    page = fetch_html(PATH_MAP[t], ts)
                    names = parse_list(page, t)[:30]
                    snap_note = from_ts(ts)
                    meta.setdefault(date, {})[t] = {"snapshot": snap_note, "count": len(names)}
                    print(date, t, len(names), snap_note)
                    for rank, name in enumerate(names, 1):
                        con.execute("INSERT OR REPLACE INTO trending(date,type,rank,name,snapshot) VALUES(?,?,?,?,?)",
                                    (date, t, rank, name, snap_note))
                    con.commit()
                except Exception as e:
                    print(date, t, "FAIL", e)
            else:
                print(date, t, "无快照，跳过")

            # ---- 第二页（?p=1，即 HF 第 2 页，rank 31-60）：独立处理，只加当天有存档的 ----
            p2_ts = next((s for s in snap_pool_p2[t] if s[:8] == to_ts(date)), None)
            if not p2_ts:
                continue
            try:
                page2 = fetch_html(P2_SUFFIX[t], p2_ts)
                names2 = parse_list(page2, t)[:30]
                snap2 = from_ts(p2_ts)
                meta.setdefault(date, {}).setdefault(t, {})["p2_snapshot"] = snap2
                print(date, t, "p2", len(names2), snap2)
                for rank, name in enumerate(names2, 31):
                    con.execute("INSERT OR REPLACE INTO trending(date,type,rank,name,snapshot) VALUES(?,?,?,?,?)",
                                (date, t, rank, name, snap2))
                con.commit()
            except Exception as e:
                print(date, t, "p2 FAIL", e)

    with open(os.path.join(BASE, "data", "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    total = con.execute("SELECT COUNT(*) FROM trending").fetchone()[0]
    print(f"\n完成：{total} 行 · 日期 {dates[0]}~{dates[-1]} · DB={db_path}")
    con.close()


if __name__ == "__main__":
    main()
