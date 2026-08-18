# 北大双项目协同设计 v1（原项目 DESIGN）

> **📦 仓库文件说明（开源整理时补充）**：本文是原始项目 `climber_pro2/DESIGN.md` 的全文，
> 记录"搜索（P1）→ 判定 → 网络（P2）"两阶段的设计方案（v1 设计稿，尚未完整实施）。
> 文中的目录重组建议与开源整理后的实际布局存在差异：实际采用 `tools/pku/` + `data/` +
> `outputs/pku/` 的仓库级结构；接口文件 `top10_strict_pku.latest.json` 与 `pku_network.db`
> 均为可重建产物，未入库。阅读时以 `tools/pku/` 现行代码为准。

# D:\climber_pro2 双项目协同设计

> 目标：把「搜索 Top10（P1）」与「网络可视化（P2）」两个递进项目，
> 从"各自独立跑、手动衔接"升级为"接口契约 + 一键流水线"。
> 本文档是设计方案（v1），实施前请确认。

---

## 1. 现状盘点（2026-08-18）

| 文件 | 归属 | 角色 |
|---|---|---|
| `pku_final.py` | P1 搜索 | 四渠道采集 → 判定 → 宽松主榜 |
| `verification_results.json` | P1 判定 | **核心资产**：205 条人工判定表（含 current_status 时点字段） |
| `.final_cache.json` | P1 缓存 | 请求缓存（sha1 URL），重跑加速 |
| `pku_final_report_2026*.md` | P1 产物 | 宽松主榜报告（8 份历史版本） |
| `top30_20260817-1935.md` | P1 产物 | 宽松榜 Top30（带时间戳归档） |
| `top10_current_2026*.md` | P1 产物 | 严格榜 Top10 + 全量状态表（2 份） |
| `top10_strict_pku_20260818.md` | P1 产物 | 纯 10 人名单 |
| `fetch_network.py` | P2 采集 | 抓 following/followers → SQLite + 统计 |
| `pku_network.db` | P2 数据 | SQLite（nodes/edges，172 节点 / 211 边） |
| `build_html.py` | P2 展示 | 内嵌 D3 + 数据生成自包含网页 |
| `pku_network.html` / `pku_network_data.js` | P2 产物 | 可视化网页 + 数据中间文件 |
| `d3.min.js` | P2 依赖 | D3 v7 本地副本 |

**一句话现状**：P1 出名单靠人眼读报告，P2 的种子名单（`fetch_network.py` 顶部 `SEEDS = [...]`）是**硬编码**——P1 更新后 P2 不会自动跟随。

---

## 2. 问题诊断

1. **无接口契约（最核心）**：`fetch_network.py` 的 `SEEDS` 硬编码 10 人。每次严格榜变化，要手动改代码。两个项目名义上递进，实际是断开的。
2. **判定表 143 个 CURRENT_PKU 是历史累计**（含旧池 8-17 前数据），不能直接全表筛当种子——"本轮严格榜"必须是 **本轮主榜 ∩ current_status==CURRENT_PKU**。这个交集目前只存在于人工脑子/报告里，没有固化。
3. **目录平铺**：代码、数据、产物混在根目录，无法区分"可重建的"与"核心资产"。
4. **无一键串联**：P1 → 人工复核 → P2 的步骤靠记忆，中间容易漏掉"新面孔人工判定"这个关键插槽。

---

## 3. 目标架构

### 3.1 数据流（单向依赖，无环）

```
┌─────────────── P1 搜索阶段 ───────────────┐   ┌────────── P2 网络阶段 ──────────┐
│  渠道采集 → 判定查表 → 宽松主榜           │   │  抓关注网络 → SQLite统计 → 网页   │
└──────────────────────────────────────────┘   └────────────────────────────────┘
        │              ↑                             ↑
        │      判定表（共享资产）             接口文件（契约）
        └──────────→ 人工复核插槽 ──────────→  top10_strict_pku.latest.json
                     （新面孔现场核）                （本轮严格 Top10）
```

- **P1 产出**：宽松主榜 + 判定表（写入）+ 严格榜接口文件（生成）
- **P2 消费**：只读接口文件，不知道 P1 内部怎么跑的
- **判定表**：P1 写、P1/P2 都读（P2 网络图标注种子身份时也查），是唯一共享资产

### 3.2 目录结构（建议重组）

```
D:\climber_pro2\
├── README.md                  # 总览 + 运行手册
├── DESIGN.md                  # 本文档
├── run_all.py                 # 一键流水线：P1 → 复核插槽 → P2
├── pipeline\
│   ├── pku_final.py           # P1：搜索 + 判定（宽松榜）
│   └── fetch_network.py       # P2：采集 + 统计 + 建库（读接口文件，不再硬编码）
├── build\
│   └── build_html.py          # P2：生成网页
├── data\                      # 核心资产（只增不改，随项目永存）
│   ├── verification_results.json   # 判定表
│   └── .final_cache.json           # 搜索缓存（删了=重新联网采集）
├── interface\                 # 项目间契约（最新版无时间戳，可覆盖）
│   └── top10_strict_pku.latest.json
├── db\
│   └── pku_network.db         # 网络数据库（重跑覆盖，可随时重建）
└── output\                    # 带时间戳产物（归档，不删）
    ├── pku_final_report_*.md / top30_*.md / top10_current_*.md
    └── pku_network.html / pku_network_data.js
```

**命名约定**：
- `*.latest.json` = 接口（无时间戳，P1 每次覆盖）
- `*_YYYYMMDD-HHMM.*` = 产物（带时间戳，只增不改，归档）
- `data/` 下 = 资产（判定表只增改单条记录，不重写全表；缓存可删）

---

## 4. 接口契约（本设计的关键）

### 4.1 接口文件 `interface/top10_strict_pku.latest.json`

```json
{
  "generated_at": "2026-08-18T12:30:00+08:00",
  "source_report": "pku_final_report_20260818-1219.md",
  "seed_pool": "主榜 ∩ current_status==CURRENT_PKU",
  "top10": [
    {"rank": 1, "username": "PKUWilliamYang", "followers": 38, "role": "王选所助理教授"},
    ...
  ]
}
```

### 4.2 生成规则（P1 侧，`run_all.py` 自动做）

1. 解析最新 `pku_final_report_*.md` 主榜名单（程序已有此能力）
2. 逐一查判定表 `current_status`：
   - `CURRENT_PKU` → 进严格池
   - `NOT_CURRENT` → 剔除（负向优先，一票否决）
   - **不在表里 / `UNCLEAR_CURRENT` 且粉丝 ≥ 5** → 进"待人工判定"清单，**暂停流水线**
3. 严格池按粉丝降序取前 10 → 写接口文件
4. 若有待判定项：打印清单 → 人工现场核 → 补判定表 → 重跑第 2 步

### 4.3 消费规则（P2 侧，`fetch_network.py` 改造）

```python
# 删除硬编码 SEEDS，改为：
SEEDS = [u["username"] for u in json.load(open(r"D:\climber_pro2\interface\top10_strict_pku.latest.json"))["top10"]]
```

**收益**：P1 更新 → 接口文件覆盖 → P2 重跑即自动跟随新名单，零手动修改。

---

## 5. 运行流程（run_all.py 一键）

```
P1: pku_final.py                # 采集 + 判定，出宽松主榜
    │
    ▼
复核插槽: 主榜 ∩ 判定表 → 严格池
    │
    ├─ 有新面孔/UNCLEAR → 打印待判定清单，暂停，等人工补表
    │
    ▼
生成 interface/top10_strict_pku.latest.json
    │
    ▼
P2: fetch_network.py            # 读接口 → 抓关注网络 → SQLite + 统计
    │
    ▼
    build_html.py               # 生成 pku_network.html
    │
    ▼
打印摘要：严格 Top10 + 入度/出度/综合前三
```

三种运行模式：
- `python run_all.py` —— 全流程（含复核插槽暂停）
- `python run_all.py --skip-check` —— 跳过人工插槽（沿用旧接口，仅重跑 P2）
- `python run_all.py --stage P1` / `--stage P2` —— 单阶段重跑

---

## 6. 实施步骤（建议顺序）

| 步骤 | 内容 | 收益 | 风险 |
|---|---|---|---|
| 1 | `fetch_network.py` 改读接口文件（先手动生成一份 latest.json） | P2 立刻摆脱硬编码 | 低 |
| 2 | 目录重组：pipeline/ build/ data/ interface/ db/ output/ + 更新各脚本路径常量 | 可维护性 | 中（一次性改路径） |
| 3 | 写 `run_all.py`（含复核插槽逻辑） | 一键串联 | 中 |
| 4 | 写 `README.md` 运行手册 | 新人可跑 | 低 |

**建议先做步骤 1**：收益最大、风险最低，验证接口契约成立后再动目录。

---

## 7. 口径与约定（长期）

1. **判定表 append-only**：`verification_results.json` 是项目最值钱的人工资产，只增记录、只改单条（如 ZrrSkywalker 修正），永不整体重写。
2. **负向优先**：`NOT_PKU` / `NOT_CURRENT` 一票否决，任何组织自动确认不能顶掉。
3. **时点陷阱**：判定"当前单位"只用时间戳最新证据（A 级）；GitHub bio / 主页是快照（B 级，只能证"曾在"）。
4. **缓存策略**：`.final_cache.json` 保留（二次跑秒出）；要最新数据就删掉它重跑（约 5 分钟）。
5. **网络口径**：入度=被关注次数（种子=粉丝数；邻居=被几个种子关注）；出度=关注数（仅种子已采集，邻居为 0）。重跑 `fetch_network.py` 会覆盖 `pku_network.db`。
