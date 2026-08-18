# -*- coding: utf-8 -*-
"""抓取北大 HF 严格 Top10 的关注网络 -> SQLite + 网页数据 JS"""
import json, sqlite3, time, urllib.request, os, sys, datetime

SEEDS = ["PKUWilliamYang","Lingaaaaaaa","zhwang4ai","jiaruz2","YuchuanTian",
         "fairyang","phython96","tyfeld","feifeiobama","BitStarWalkin"]
# 仓库根目录（本脚本位于 tools/pku/ 下）：数据库写 data/（gitignore），网页数据写 data/（供 build_html.py 内嵌）
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB   = os.path.join(ROOT, "data", "pku_network.db")
JS   = os.path.join(ROOT, "data", "pku_network_data.js")

# ---------- 限流网络层（唯一网络入口） ----------
class Net:
    def __init__(self, min_interval=0.15):
        self.last = 0.0
        self.min_interval = min_interval
        self.req_count = 0
    def _throttle(self):
        dt = time.time() - self.last
        if dt < self.min_interval:
            time.sleep(self.min_interval - dt)
    def get(self, url, tries=4):
        for i in range(tries):
            self._throttle()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    body = r.read().decode("utf-8")
                    self.last = time.time()
                    self.req_count += 1
                    return json.loads(body)
            except urllib.error.HTTPError as e:
                self.last = time.time()
                if e.code == 429:
                    wait = 5 * (2 ** i)
                    print(f"  429 限流，等 {wait}s 重试...")
                    time.sleep(wait)
                    continue
                if e.code in (403, 401):
                    return None  # 无权限，当空处理
                raise
            except Exception as e:
                self.last = time.time()
                if i == tries - 1:
                    print(f"  请求失败({e})，放弃")
                    return None
                time.sleep(3 * (2 ** i))
        return None

def fetch_all(net, user, kind):
    """kind: following | followers。分页抓全，返回 [(user, fullname, type), ...]"""
    out, page = [], 1
    while True:
        url = f"https://huggingface.co/api/users/{user}/{kind}?limit=100&page={page}"
        data = net.get(url)
        if not data:  # None 或空
            break
        if not isinstance(data, list) or len(data) == 0:
            break
        for it in data:
            u = it.get("user")
            if u:
                out.append((u, it.get("fullname") or "", it.get("type") or "user"))
        if len(data) < 100:
            break
        page += 1
    return out

# ---------- 采集 ----------
def main():
    net = Net()
    print(f"[1/4] 抓取关注/粉丝网络（10 个种子）")
    data = {}   # user -> {"fullname":..,"following":set,"followers":set,"is_seed":bool}
    for s in SEEDS:
        data[s] = {"fullname": "", "following": set(), "followers": set(), "is_seed": True}
    for i, s in enumerate(SEEDS, 1):
        fol_w = fetch_all(net, s, "following")
        fol_rs = fetch_all(net, s, "followers")
        data[s]["following"] = {u for u, _, _ in fol_w}
        data[s]["followers"] = {u for u, _, _ in fol_rs}
        # 邻居节点信息（优先取 fullname 非空的）
        for u, fn, _ in fol_w + fol_rs:
            if u not in data:
                data[u] = {"fullname": "", "following": set(), "followers": set(), "is_seed": False}
            if fn and not data[u]["fullname"]:
                data[u]["fullname"] = fn
        print(f"  [{i:2d}/10] {s:16s} following={len(data[s]['following']):4d}  followers={len(data[s]['followers']):4d}")
    print(f"  共抓取 {net.req_count} 个请求，节点 {len(data)} 个")

    # ---------- 统计 ----------
    print("[2/4] 统计入度/出度")
    nodes = []
    for u, d in data.items():
        if d["is_seed"]:
            out_deg = len(d["following"])   # 种子出度 = 关注总数
            in_deg  = len(d["followers"])   # 种子入度 = 粉丝总数
        else:
            out_deg = 0                     # 邻居出度未知（未采集其关注）
            in_deg  = sum(1 for s in SEEDS if u in data[s]["following"])  # 被几个种子关注
        nodes.append({"user": u, "fullname": d["fullname"], "is_seed": d["is_seed"],
                      "in_degree": in_deg, "out_degree": out_deg,
                      "total": in_deg + out_deg})
    nodes.sort(key=lambda x: (-x["total"], -x["in_degree"]))

    edges = []
    eset = set()
    for s in SEEDS:
        for f in data[s]["following"]:
            if f in data:
                eset.add((s, f))
        for fr in data[s]["followers"]:
            if fr in data:
                eset.add((fr, s))
    edges = [{"source": a, "target": b} for a, b in sorted(eset)]
    print(f"  节点 {len(nodes)}，边 {len(edges)}")

    # ---------- SQLite ----------
    print("[3/4] 写入 SQLite")
    if os.path.exists(DB):
        os.remove(DB)
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("""CREATE TABLE nodes(
        user TEXT PRIMARY KEY, fullname TEXT, is_seed INTEGER,
        in_degree INTEGER, out_degree INTEGER, total_degree INTEGER)""")
    c.execute("""CREATE TABLE edges(
        follower TEXT, followee TEXT, PRIMARY KEY(follower, followee))""")
    c.execute("CREATE INDEX idx_edges_followee ON edges(followee)")
    c.executemany("INSERT OR REPLACE INTO nodes VALUES(?,?,?,?,?,?)",
                  [(n["user"], n["fullname"], 1 if n["is_seed"] else 0,
                    n["in_degree"], n["out_degree"], n["total"]) for n in nodes])
    c.executemany("INSERT OR REPLACE INTO edges VALUES(?,?)",
                  [(e["source"], e["target"]) for e in edges])
    # 统计榜单表
    def top(query, n=15):
        c.execute(query, (n,))
        return [{"user": r[0], "fullname": r[1], "is_seed": bool(r[2]),
                 "in": r[3], "out": r[4], "total": r[5]} for r in c.fetchall()]
    top_in  = top("SELECT user,fullname,is_seed,in_degree,out_degree,total_degree FROM nodes WHERE in_degree>0 ORDER BY in_degree DESC, total_degree DESC LIMIT ?")
    top_out = top("SELECT user,fullname,is_seed,in_degree,out_degree,total_degree FROM nodes ORDER BY out_degree DESC, total_degree DESC LIMIT ?")
    top_all = top("SELECT user,fullname,is_seed,in_degree,out_degree,total_degree FROM nodes WHERE total_degree>0 ORDER BY total_degree DESC, in_degree DESC LIMIT ?")
    conn.commit()
    n_nodes = c.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    n_edges = c.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
    conn.close()
    print(f"  DB: {n_nodes} 节点 / {n_edges} 边")

    # ---------- 导出 JS ----------
    print("[4/4] 导出网页数据")
    payload = {
        "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "seeds": SEEDS,
        "nodes": nodes,
        "edges": edges,
        "top_in": top_in, "top_out": top_out, "top_all": top_all,
        "stats": {"nodes": n_nodes, "edges": n_edges}
    }
    with open(JS, "w", encoding="utf-8") as f:
        f.write("window.PKU_NET = ")
        json.dump(payload, f, ensure_ascii=False)
        f.write(";\n")
    print("  ->", JS)

if __name__ == "__main__":
    main()
