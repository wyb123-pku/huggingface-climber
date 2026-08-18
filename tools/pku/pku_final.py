#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pku_final.py — 北大 HF 成员 TopN（精简可复现版 v2）
====================================================
渠道设计（依据 top20_channel_efficiency_20260817 溯源实证：三渠道合并覆盖 Top20 20/20）：
  C1 组织成员   : 名字带 pku/peking/PKU 的组织 + 实证北大实验室组织 + quicksearch 搜组织 + 模型 id 组织部分
  C2 GitHub bio : search/users "pku/peking/beida/Peking University in:bio" → login 作为 HF 同名候选
  C3 资源作者   : quicksearch q=pku/peking（不带 type）→ 模型/数据集/空间 提交者（PKUWilliamYang 的稳定入口）
  C4 关键词用户 : quicksearch q=pku/peking type=user（补充）

判定（查表原则：程序只采集+排序+打包证据，判定走简单规则 + 人工清单）：
  - 组织成员且粉丝≥VERIFY_FLOOR → POSITIVE 进主榜（组织为北大实体）
  - 非组织（资源作者/关键词/bio）且粉丝≥VERIFY_FLOOR → 人工判定清单
  - 粉丝 < VERIFY_FLOOR → 记录但不判定（Top 边界在 5 粉）

用法：python pku_final.py [--top 30]
"""
import sys, json, time, hashlib, urllib.parse, re, os

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass
import requests

# ---------------- 参数（全部在此） ----------------
TOP_N = 30                  # 榜单人数
VERIFY_FLOOR = 5            # 人工判定粉丝下限
# 仓库根目录（本脚本位于 tools/pku/ 下）：数据/缓存读 data/，报告写 outputs/pku/
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE_FILE = os.path.join(ROOT, "data", ".final_cache.json")
UA = "pku-final/2.0 (local research script)"

# HF 登录令牌（可选）：设置后启用 C5 全量用户名搜索（/api/users?search= 匿名 401 需登录）
# 获取：HF 网页 Settings → Access Tokens → New token (read) → 环境变量 HF_TOKEN 或直接填到下面
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip()

# 名字带 pku/peking/PKU 的组织（用户指定主渠道）
ORG_NAME_PKU = ["PekingU", "PKU", "PKU-Alignment", "pkuAI4M", "DAGroup-PKU",
                "PKUDigitalHealth", "PKU-TANGENT", "PKU-DS-LAB", "PekingUniversity",
                "peking", "PKU-ONELab", "PKU-Baichuan-MLSystemLab", "PKU-MoCCA",
                "pkuaiweb", "pkupie", "pkusc", "PKU-VaLuE-Lab", "PekingUniv",
                "PKU-AI", "pku-lab-1806-llm", "PKU-EMBL"]

# 名字不带 pku 但实证是北大实验室（Top20 溯源：Gen-Verse 4人 / CraftJarvis 2人 / AI4Math 1人）
ORG_KNOWN_LABS = ["Gen-Verse", "CraftJarvis", "DeepDok", "Data-Mixkit",
                  "WisdomShell", "PHBS", "aaa521"]

# ===== 判定规则（查表：程序只采集排序，判定走旧验证池 + 组织可信度） =====
# 高可信组织（旧验证池 100% 确认率，或名字带 PKU 且未证伪）：成员自动 POSITIVE
HIGH_CONF_ORGS = {"PKU-ONELab", "PKU-Baichuan-MLSystemLab", "Gen-Verse", "WisdomShell",
                  "PKU-MoCCA", "pkuaiweb", "CraftJarvis", "pkupie", "DAGroup-PKU",
                  "pkusc", "PKU-VaLuE-Lab", "PHBS", "PKU-EMBL", "DeepDok",
                  "Data-Mixkit", "PekingUniversity", "PekingUniv", "PKUDigitalHealth",
                  "PKU-DS-LAB", "pku-lab-1806-llm", "peking", "aaa521"}
# 需人工判定组织（旧验证池确认率 <100% 或 0 样本）：
#   PekingU 80% / PKU-Alignment 75% / pkuAI4M 93%（有外校噪音）
#   PKU 0% / PKU-TANGENT 0%（PKU-TANGENT 成员 albertvillanova 509粉 是 HF 员工）
#   BIGAI 0%（北京智源，成员全外校）/ pkuschool 0%（北大附中）
#   AI4Math（8-18 修正）：北大董彬课题组与外部合作者共建社区，成员含 UW/Stanford/CUHK 等外校
#     （liujch1998=UW PhD、lupantech=Stanford postdoc、CaraJ=CUHK MMLab），不再自动确认
REQUIRE_ORG = {"PekingU", "PKU-Alignment", "pkuAI4M", "PKU", "PKU-TANGENT",
               "BIGAI", "pkuschool", "AI4Math"}
# 旧人工验证池（199 条）作为判定表：CONFIRMED_PKU→确认 / NOT_PKU→排除 / LIKELY→弱确认 / UNCLEAR→待定
JUDGE_FILE = os.path.join(ROOT, "data", "verification_results.json")
# 追加判定：旧池之外、历史已人工确认的用户（A 级 GitHub 自述，本次渠道捞到后直接进主榜）
EXTRA_CONFIRMED = {"TobiasLee", "feifeiobama"}   # TobiasLee: PhD@HKU, Prev.Master@PKU；feifeiobama: PhD@PKU

# 已排除噪音：zero-gpu-explorers（748 人 HF 官方社区组织，曾让验证队列 39→486）

ORG_EXTRA_QUERIES = ["pku", "peking"]            # quicksearch 补组织
KW_QUERIES = ["pku", "peking"]                    # 资源/用户关键词
GH_BIO_QUERIES = ["pku in:bio", "peking in:bio", "beida in:bio",
                  '"Peking University" in:bio', '"Peking Univ" in:bio']

HF_API = "https://huggingface.co/api"
GH_API = "https://api.github.com"


# ---------------- 网络层（唯一入口 + 全局限流 + sha1 缓存） ----------------
class Net:
    def __init__(self):
        self.cache = {}
        if os.path.exists(CACHE_FILE):
            try:
                self.cache = json.load(open(CACHE_FILE, encoding="utf-8"))
            except Exception:
                self.cache = {}
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA})
        if HF_TOKEN:
            self.s.headers.update({"Authorization": f"Bearer {HF_TOKEN}"})
        self.last = 0.0

    def get(self, url, min_interval=0.15):
        key = hashlib.sha1(url.encode()).hexdigest()
        if key in self.cache:
            st, _ = self.cache[key]
            if st != 429:      # 429 限流缓存视为失效，重新请求
                return self.cache[key]
        dt = time.time() - self.last
        if dt < min_interval:
            time.sleep(min_interval - dt)
        try:
            r = self.s.get(url, timeout=20)
            res = [r.status_code, r.text]
        except Exception as e:
            res = [0, str(e)]
        self.last = time.time()
        self.cache[key] = res
        json.dump(self.cache, open(CACHE_FILE, "w", encoding="utf-8"))
        return res

    def get_json(self, url, min_interval=0.15):
        st, body = self.get(url, min_interval)
        if st != 200 or not body:
            return None
        try:
            return json.loads(body)
        except Exception:
            return None


net = Net()


# ---------------- 渠道 2：GitHub bio ----------------
def gh_bio_logins():
    logins = set()
    for q in GH_BIO_QUERIES:
        url = f"{GH_API}/search/users?q={urllib.parse.quote(q)}&per_page=100"
        data = net.get_json(url, min_interval=2.1)
        if data:
            for it in data.get("items", []):
                if it.get("login"):
                    logins.add(it["login"])
    return logins


# ---------------- 渠道 3+4：quicksearch 资源作者 / 关键词用户 ----------------
def quicksearch_owners():
    owners, kw_users, extra_orgs = set(), set(), set()
    for q in KW_QUERIES:
        # C3 资源（不带 type，取模型/数据集/空间提交者）
        data = net.get_json(f"{HF_API}/quicksearch?q={urllib.parse.quote(q)}")
        if data:
            for key in ("models", "datasets", "spaces"):
                for it in data.get(key, []):
                    mid = it.get("id") or it.get("modelId") or ""
                    orgp = mid.split("/")[0] if "/" in mid else ""
                    # 提交者字段
                    owner = it.get("submittedBy") or it.get("author") or ""
                    if isinstance(owner, dict):
                        owner = owner.get("user") or owner.get("username") or ""
                    # cardData.author
                    cd = it.get("cardData") or {}
                    a = cd.get("author") or ""
                    # 模型 id 带 pku 且无作者 → 查详情取 author
                    if not owner and orgp and re.search(r"pku|peking", orgp, re.I):
                        detail = net.get_json(f"{HF_API}/models/{mid}")
                        if detail:
                            owner = detail.get("author") or detail.get("submittedBy") or ""
                            if isinstance(owner, dict):
                                owner = owner.get("user") or owner.get("username") or ""
                    for o in (owner, a):
                        if isinstance(o, str) and o and o.lower() not in ("", "unknown", "hf-internal-testing"):
                            owners.add(o)
                    # 模型 id 组织部分（如 pkumc/distilbert → pkumc）补入组织清单
                    if orgp and re.search(r"pku|peking|pkumc", orgp, re.I):
                        extra_orgs.add(orgp)
        # C4 用户（type=user）
        data = net.get_json(f"{HF_API}/quicksearch?q={urllib.parse.quote(q)}&type=user")
        if data:
            for u in data.get("users", []):
                n = u.get("user") or u.get("username") or ""
                if n:
                    kw_users.add(n)
    return owners, kw_users, extra_orgs


# ---------------- 渠道 5：全量用户名搜索（需 HF_TOKEN 登录） ----------------
# /api/users?search= 匿名 401；登录后可全量搜用户名，突破 quicksearch 只返 top3 的限制
# 实证缺口：pkuHaowei（名字带 pku 但 quicksearch 捞不到）仅此渠道可达
def users_name_search():
    if not HF_TOKEN:
        print("  [C5 跳过] 未设置 HF_TOKEN（export HF_TOKEN=hf_xxx 后启用全量用户名搜索）")
        return set()
    hits = set()
    for q in ("pku", "peking"):
        data = net.get_json(f"{HF_API}/users?search={urllib.parse.quote(q)}&limit=1000")
        if not data:
            print(f"  [C5] search={q} 请求失败（检查 token 是否有效）")
            continue
        for it in data:
            # 组织也是 user 对象（type=org），排除只留个人
            if it.get("type") == "org" or it.get("isOrg"):
                continue
            n = it.get("user") or it.get("name") or ""
            if n and re.search(r"pku|peking", n, re.I):
                hits.add(n)
    print(f"  [C5] 全量用户名搜索命中 {len(hits)} 个个人用户")
    return hits


# ---------------- 渠道 1：组织成员 ----------------
def fetch_org_members(org):
    data = net.get_json(f"{HF_API}/organizations/{org}/members?limit=1000")
    names = set()
    if not data:
        return names
    for m in data:
        u = m.get("user") if isinstance(m, dict) else None
        if isinstance(u, dict):
            u = u.get("username") or u.get("user")
        if isinstance(u, str) and u:
            names.add(u)
        elif isinstance(m, dict) and m.get("username"):
            names.add(m["username"])
    return names


# ---------------- 验证：overview 拿粉丝数 ----------------
def fetch_overview(u, rate_limited=None):
    data = net.get_json(f"{HF_API}/users/{u}/overview")
    if data is None:
        st, body = net.get(f"{HF_API}/users/{u}/overview")
        if st == 429 and rate_limited is not None:
            rate_limited.append(u)
        return None
    return (data.get("numFollowers", 0), data.get("name") or "")


# ---------------- 主流程 ----------------
def main():
    print("== C2 GitHub bio ==")
    gh = gh_bio_logins()
    print(f"  login {len(gh)} 个")

    print("== C3 资源作者 / C4 关键词用户 ==")
    owners, kw_users, extra_orgs = quicksearch_owners()
    print(f"  资源作者 {len(owners)} 个，关键词用户 {len(kw_users)} 个，模型id补组织 {len(extra_orgs)} 个")

    print("== C5 全量用户名搜索（需 HF_TOKEN）==")
    name_hits = users_name_search()

    print("== C1 组织成员 ==")
    orgs = sorted(set(ORG_NAME_PKU) | set(ORG_KNOWN_LABS) | REQUIRE_ORG | extra_orgs)
    org_members = {}
    for org in orgs:
        ms = fetch_org_members(org)
        org_members[org] = ms
        print(f"  {org:<24} {len(ms):>4} 人")
    print(f"  组织数 {len(orgs)}，成员合计 {sum(len(v) for v in org_members.values())}")

    # 合并候选（渠道标记）
    cand_chan = {}
    for org, ms in org_members.items():
        for u in ms:
            cand_chan.setdefault(u, set()).add(f"组织:{org}")
    for u in owners:
        cand_chan.setdefault(u, set()).add("资源作者")
    for u in kw_users:
        cand_chan.setdefault(u, set()).add("关键词用户")
    for u in name_hits:
        cand_chan.setdefault(u, set()).add("用户名搜索")
    for u in gh:
        cand_chan.setdefault(u, set()).add("GitHub bio")
    print(f"\n候选池（去重）: {len(cand_chan)} 人")

    # overview 拿粉丝数
    print("== 拉取粉丝数 ==")
    info = {}
    rate_limited = []
    total = len(cand_chan)
    for i, u in enumerate(sorted(cand_chan), 1):
        ov = fetch_overview(u, rate_limited)
        if ov is not None:
            orgs_of = sorted(o for o, ms in org_members.items() if u in ms)
            info[u] = (ov[0], ov[1], orgs_of, cand_chan[u])
        if i % 300 == 0 or i == total:
            print(f"  {i}/{total} 已确认 {len(info)} 人" + (f"，限流 {len(rate_limited)}" if rate_limited else ""))

    # 429 限流用户：等 70 秒统一重试
    if rate_limited:
        print(f"  429 限流 {len(rate_limited)} 人，等待 70s 重试…")
        time.sleep(70)
        still = []
        for u in rate_limited:
            ov = fetch_overview(u, still)
            if ov is not None:
                orgs_of = sorted(o for o, ms in org_members.items() if u in ms)
                info[u] = (ov[0], ov[1], orgs_of, cand_chan[u])
        print(f"  重试后成功 {len(rate_limited) - len(still)} 人，仍失败 {len(still)} 人")

    # 判定表（旧人工验证池 199 条；key 统一小写，防 GH/HF 大小写差异）
    judge = {}
    if os.path.exists(JUDGE_FILE):
        try:
            for r in json.load(open(JUDGE_FILE, encoding="utf-8")):
                judge[r["username"].lower()] = r["verdict"]
        except Exception:
            pass
    print(f"判定表加载 {len(judge)} 条")

    # 分类（查表优先：旧池确认→POSITIVE / NOT_PKU→排除；新候选看高可信组织）
    confirmed, need_check, low, excluded = [], [], [], []
    for u, (f, fn, orgs_of, chans) in info.items():
        rec = (f, u, fn, orgs_of, chans)
        jv = judge.get(u.lower())
        if jv is None and u.lower() in {x.lower() for x in EXTRA_CONFIRMED}:
            jv = "CONFIRMED_PKU"
        auto = [o for o in orgs_of if o in HIGH_CONF_ORGS]
        # 负向优先（铁律）：判定表 NOT_PKU 一票否决，即使在高可信组织里（8-18 修复：
        # LanguageBind 在 Data-Mixkit 却被人工判 NOT_PKU，原逻辑被组织自动确认顶掉）
        if jv == "NOT_PKU":
            excluded.append(rec)
        elif jv == "CONFIRMED_PKU" or jv == "LIKELY_PKU" or (auto and f >= VERIFY_FLOOR):
            (confirmed if f >= VERIFY_FLOOR else low).append(rec)
        elif jv == "UNCLEAR" and not auto:
            excluded.append(rec)
        elif f >= VERIFY_FLOOR:
            need_check.append(rec)
        else:
            low.append(rec)
    confirmed.sort(key=lambda x: (-x[0], x[1]))
    need_check.sort(key=lambda x: (-x[0], x[1]))
    excluded.sort(key=lambda x: -x[0])
    low.sort(key=lambda x: -x[0])

    # 注：不做旧池补录——渠道未命中的确认用户不进榜（用户决策）。
    # 实证：pkuHaowei 名字带 pku 也捞不到，因 HF 匿名接口限制——
    #   quicksearch 每词仅返 top3 用户；/api/users?search= 全量搜索需登录(401)。

    print(f"\n确认(≥{VERIFY_FLOOR}粉): {len(confirmed)}  待判定: {len(need_check)}  排除: {len(excluded)}  低粉: {len(low)}")

    # ---------------- 报告 ----------------
    lines = []
    A = lines.append
    A("# 北大 HF 成员 TopN（精简可复现版 v2 结果）")
    A("")
    A(f"- 生成时间：{time.strftime('%Y-%m-%d %H:%M')}")
    A(f"- 渠道：C1 组织成员（{len(orgs)} 组织）+ C2 GitHub bio（{len(gh)} login）+ C3 资源作者（{len(owners)}）+ C4 关键词用户（{len(kw_users)}）"
      + (f" + C5 用户名搜索（{len(name_hits)}，需 HF_TOKEN）" if HF_TOKEN else "（C5 未启用：无 HF_TOKEN）"))
    A(f"- 候选池 {len(cand_chan)} 人 → HF 确认 {len(info)} 人 → 确认 {len(confirmed)} + 待判定 {len(need_check)} + 排除 {len(excluded)}")
    A(f"- 判定：旧验证池查表（CONFIRMED/LIKELY→确认，NOT_PKU→排除）+ 高可信组织成员自动确认；其余 ≥{VERIFY_FLOOR} 粉进人工判定；<{VERIFY_FLOOR} 粉不计榜")
    A("")
    A("## 一、主榜（确认，粉丝 ≥ %d）" % VERIFY_FLOOR)
    A("")
    A("| # | 用户名 | 粉丝 | 全名 | 组织（渠道证据） | 判定来源 |")
    A("|---:|---|---:|---|---|---|")
    for i, (f, u, fn, orgs_of, chans) in enumerate(confirmed[:TOP_N], 1):
        fn = (fn or "-").replace("|", "/")
        orgs_s = ",".join(orgs_of[:3]) or "-"
        jv = judge.get(u.lower(), "")
        if jv == "" and u.lower() in {x.lower() for x in EXTRA_CONFIRMED}:
            jv = "EXTRA"
        if "旧池补录" in chans:  # 已废弃，仅防御
            src = "旧池确认·渠道未命中"
        elif jv == "EXTRA":
            src = "追加确认（历史人工验证）"
        elif jv in ("CONFIRMED_PKU", "LIKELY_PKU"):
            src = "旧池确认"
        else:
            src = "高可信组织"
        A(f"| {i} | {u} | {f} | {fn} | {orgs_s} | {src} |")
    if len(confirmed) > TOP_N:
        A(f"| … | （确认共 {len(confirmed)} 人，此处列前 {TOP_N}） | | | | |")
    A("")
    A("## 二、待人工判定清单（粉丝 ≥ %d，证据不足）" % VERIFY_FLOOR)
    A("")
    A("| 粉丝 | 用户名 | 全名 | 渠道 | 组织 |")
    A("|---:|---|---|---|---|")
    for f, u, fn, orgs_of, chans in need_check:
        fn = (fn or "-").replace("|", "/")
        ch_s = ",".join(sorted(chans))
        orgs_s = ",".join(orgs_of[:3]) or "-"
        A(f"| {f} | {u} | {fn} | {ch_s} | {orgs_s} |")
    A("")
    A("## 三、已排除（旧验证池 NOT_PKU/无高可信组织，粉丝 ≥ %d）" % VERIFY_FLOOR)
    A("")
    A("| 粉丝 | 用户名 | 组织 | 旧判定 |")
    A("|---:|---|---|---|")
    for f, u, fn, orgs_of, chans in excluded:
        orgs_s = ",".join(orgs_of[:3]) or "-"
        A(f"| {f} | {u} | {orgs_s} | {judge.get(u,'-')} |")
    A("")
    A("## 四、渠道统计")
    A("")
    A("| 渠道 | 原始候选 | 进确认/待判定 | 说明 |")
    A("|------|---------|--------------|------|")
    org_all = set()
    for ms in org_members.values():
        org_all |= ms
    in_conf = sum(1 for x in confirmed if x[3])
    in_need = sum(1 for x in need_check if x[3])
    A(f"| C1 组织成员 | {len(org_all)} | {in_conf + in_need} | 高可信组织自动确认；PekingU/PKU-Alignment 等大组织进待判定 |")
    A(f"| C2 GitHub bio | {len(gh)} | {sum(1 for x in confirmed + need_check if 'GitHub bio' in x[4])} | login 同名进 HF 候选 |")
    A(f"| C3 资源作者 | {len(owners)} | {sum(1 for x in confirmed + need_check if '资源作者' in x[4])} | 模型/数据集/空间提交者 |")
    A(f"| C4 关键词用户 | {len(kw_users)} | {sum(1 for x in confirmed + need_check if '关键词用户' in x[4])} | quicksearch type=user |")
    if HF_TOKEN:
        A(f"| C5 用户名搜索 | {len(name_hits)} | {sum(1 for x in confirmed + need_check if '用户名搜索' in x[4])} | /api/users?search=（需登录） |")
    A("")
    A("## 五、低粉记录（< %d 粉，Top 边界外，仅计数）" % VERIFY_FLOOR)
    A("")
    A(f"- 低粉 HF 用户共 {len(low)} 人；其中高可信组织成员 {sum(1 for x in low if any(o in HIGH_CONF_ORGS for o in x[3]))} 人，最高粉：{low[0][0] if low else '-'}（{low[0][1] if low else ''}）")
    A("")
    A("## 六、验证口径")
    A("")
    A("- 旧验证池（199 条人工验证）是主判定表：CONFIRMED_PKU/LIKELY_PKU → 确认；NOT_PKU → 排除；UNCLEAR → 待定")
    A("- 高可信组织（旧池 100% 确认率或名字带 PKU 未证伪）成员 → 自动确认（含曾任职/在读）")
    A("- PekingU(80%)/PKU-Alignment(75%)/pkuAI4M(93%)/PKU(0%)/PKU-TANGENT(0%)/BIGAI(0%)/pkuschool(0%) 组织成员 → 一律进待人工判定")
    A("- 粉丝 < 5 不计榜：Top30 边界实测在 5 粉（第 30/31 名并列 5 粉）")

    out = os.path.join(ROOT, "outputs", "pku", f"pku_final_report_{time.strftime('%Y%m%d-%H%M')}.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    print(f"\n已写入 {out}")
    print("主榜前 10：")
    for i, (f, u, fn, orgs_of, chans) in enumerate(confirmed[:10], 1):
        print(f"  {i:>2} {f:>4}粉 {u:<20} {','.join(orgs_of[:2])}")


if __name__ == "__main__":
    main()
