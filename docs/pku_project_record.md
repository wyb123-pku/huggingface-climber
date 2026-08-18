# 北大 HuggingFace 成员 Top10 搜索 + 关注网络分析 — 项目全记录（原项目 README）

> **📦 仓库文件说明（开源整理时补充）**：本文是原始项目 `climber_pro2/` 的 README 全文，
> 记录北大成员搜索任务从碰壁到精简重写的思路发展。开源整理后目录已重组：
> `pipeline/` → `tools/pku/`，`db/`+`build/` → `data/`（gitignore），`output/` → `outputs/pku/`，
> 人工判定表入库为 `data/verification_results.json`。文中提到的 `pku_search/`（27 文件旧版）、
> `.final_cache.json`、`.top10_cache.json` 等缓存与历史报告**未入库**，属过程产物；
> 定稿版入口是 `tools/pku/pku_final.py`（P1）与 `tools/pku/fetch_network.py`（P2）。

# D:\climber_pro2 — 北大 HuggingFace 成员 Top10 搜索 + 关注网络分析

搜索 HuggingFace 上"当前在北大"的用户 Top10，并对其关注网络做入度/出度统计与可视化。
**搜索（P1）→ 判定 → 名单 → 网络（P2）→ 展示**，一条单向递进流水线。

---

## 一、思路发展过程（这份榜单是怎么做出来的）

### 阶段 0 · 起点（8-13）— 第一次全站搜索，碰壁
最初想直接搜全站：写了大而全的 `pku_search/`（27 文件 / 4000+ 行，全参数化 config.yaml）。
实测发现 HuggingFace 的搜索接口有硬限制：
- `quicksearch` 每个关键词**只返回 top3** 用户（`q=pku` 只回 PKU-Baichuan / pku-ch / pku-fanggx）
- `/api/users?search=` 匿名访问返回 **401**，必须登录 token

→ 结论：**"全站捞一遍"不可能，必须多渠道交叉 + 人工判定**。这个认知奠定了整个项目的形态。

### 阶段 1 · Top20 → Top30（8-17 上午）
第一版跑出 Top20 后，用户要求扩展到 Top30。用人工验证池 + 新捞回（TobiasLee 28 粉 / feifeiobama 9 粉）合并出 30 人榜。
此时榜单还是"程序采集 + 人工验证"两段式，验证靠 Excel/JSON 手工维护。

### 阶段 2 · 渠道效率归因（8-17 中午）— 找出最有效的搜索途径
用户问"哪些途径最有效率、能否复现"。用 `.top10_cache.json` 按 sha1(url) 反查原始响应，对 Top20 做**渠道回溯**：

| 渠道 | 贡献 | 性价比 |
|---|---|---|
| C1 组织成员（32 个组织） | 16 人 / 30 请求 | 主渠道 |
| C2 GitHub bio 搜索（5 组查询词） | 4 人独有（charlesCXK/TobiasLee/YuchuanTian/feifeiobama） | 极高 |
| C4 关键词用户（quicksearch type=user） | 1 人独有（PKUWilliamYang） | 补充 |

**实证结论**：组织 + GitHub bio + HF 关键词三渠道即可匿名复现 Top20 全部 → 这就是重写精简版的依据。

### 阶段 3 · 精简重写 pku_final.py（8-17 下午）
按用户拍板的四渠道（HF 带 pku/peking/PKU 字段的组织与模型、个人、GitHub bio 搜 pku）重写为
**350 行精简可复现版**：判定表查表化、sha1 缓存、429 限流重试、断点续跑，全流程 <5 分钟（旧版 1 小时量级）。

### 阶段 4 · 组织补全与 BIGAI 教训（8-17 晚）
用户补充："北大老师的组，不带 pku 的也算" → 补 BIGAI（朱松纯）、pkuschool 等。
**教训**：BIGAI 15 名成员 **0% 确认率**（全外校）——**名字不带 pku 不代表成员是北大的**。
于是组织分三类：`HIGH_CONF_ORGS`（自动确认）/ `REQUIRE_ORG`（需人工判定）/ 其余。

### 阶段 5 · pkuHaowei 疑云 → C5 登录方案（8-17 晚）
用户质疑：pkuHaowei 名字带 pku 为什么搜不到？
实测根因：**quicksearch 每词只返 top3**，q=pku 根本轮不到他；匿名 `/api/users?search=` 401。
→ 方案：支持 `HF_TOKEN` 环境变量 + Bearer 头 + **C5 全量用户名搜索渠道**（`/api/users?search=pku|peking&limit=1000`）。同时用户决定删掉"旧池补录"逻辑（渠道捞不到就不进榜，保证可复现性纯粹）。

### 阶段 6 · 宽松 vs 严格榜（8-17 晚 ~ 8-18）
用户要求"选出现在单位在北大的人（而不是曾经在）"。
- 定义两个口径：**宽松榜**（曾在北大即算）vs **严格榜**（当前单位在北大）
- 判定表增加 `current_status` 时点字段（CURRENT_PKU / NOT_CURRENT / UNCLEAR_CURRENT）
- 修正 ZrrSkywalker 误标（bio 写 CUHK MMLab 读博却标了 CURRENT）→ **负向优先原则**首次实证

### 阶段 7 · 三处关键缺陷修复（8-18 中午）
复核 30 人时连抓三个规则漏洞：
1. **AI4Math 不是纯北大实体**——董彬课题组 + 外部合作者社区，成员 liujch1998=UW 博士 / lupantech=斯坦福博后 / CaraJ=港中文 MMLab，全非北大 → 从自动确认挪到需人工判定
2. **负向优先漏洞**——LanguageBind（208 粉，模型项目号）已被判 NOT_PKU 却仍被"Data-Mixkit 高可信组织"顶回主榜第 2 → 修复 classify：**NOT_PKU 一票否决**
3. **LanguageBind 不是自然人**——是模型发布账号，从"人"榜剔除

修复后宽松主榜 30 人干净了，严格 Top10 与 8-17 榜完全一致（名单稳定）。

### 阶段 8 · 关注网络分析 P2（8-18 中午后）
以严格 Top10 为种子，抓取 HF 上的 following/followers（172 节点 / 211 边），统计入度/出度/综合，
写入 SQLite，并生成自包含 D3 力导向图网页。**入度最多** PKUWilliamYang（38）、**出度最多** jiaruz2（24）、
**综合并列第一** PKUWilliamYang / jiaruz2（均 38）。

### 阶段 9 · 双项目协同设计与规整（8-18）
发现 P2 的种子名单（`fetch_network.py` 顶部 `SEEDS`）是**硬编码**，P1 更新后 P2 不自动跟随。
产出 `DESIGN.md`（接口契约方案：`interface/top10_strict_pku.latest.json` 做两项目握手点），
并将目录按流水线步骤重组为 pipeline / data / db / build / output，脚本路径改为自动解析项目根。

---

## 二、方法论（榜单怎么算出来的）

### 两个口径
| 口径 | 定义 | 代表 |
|---|---|---|
| **宽松榜** | 曾在北大即算（含已毕业/已离职） | charlesCXK 232 粉（现 DeepSeek） |
| **严格榜** | 当前单位在北大（只看最新时点证据） | PKUWilliamYang 38 粉（王选所） |

**严格榜 = 本轮宽松主榜 ∩ 判定表 current_status==CURRENT_PKU**，按粉丝降序取前 10。
不能全表筛判定表——历史累计的 CURRENT_PKU 有 143 人（含旧池），必须与本轮渠道捞到的人取交集。

### 采集渠道（C1–C5）
- **C1** 组织成员：32 个组织（HF 组织页拉成员）
- **C2** GitHub bio 搜索：5 组查询词（`api.github.com/search/users?q=pku` 系列）
- **C3** 资源作者：quicksearch 模型/数据集归属者
- **C4** 关键词用户：quicksearch type=user
- **C5** 全量用户名搜索：`/api/users?search=pku|peking&limit=1000`，**需 HF_TOKEN**，未设置自动跳过

### 判定体系（核心资产）
- `verification_results.json` **205 条人工判定表**——每个人是"北大/非北大 + 当前/非当前"的结论与证据 URL
- 组织自动确认仅限 `HIGH_CONF_ORGS`（历史确认率 100%）；`REQUIRE_ORG`（PekingU/PKU-Alignment/pkuAI4M/BIGAI 等）必须查表
- **负向优先**：NOT_PKU / NOT_CURRENT 一票否决，任何组织自动确认不能顶掉（铁律，修过两次 bug）
- **时点陷阱**：判"当前单位"只用时间戳最新证据（A 级：最新 bio/公司字段/论文署名）；GitHub bio、HF 主页都是快照（B 级，只能证"曾在"）

### 边界规则（实证沉淀）
- 验证阈值向下不向上：`verify_threshold = max(X-1, 5)`，粉丝 < 5 不计榜（Top30 边界实测在 5 粉）
- 双重身份（如 phython96 在读 PhD + DeepSeek Researcher）算当前北大；纯离职（charlesCXK）不算
- 未入学不算（henry-y1 2026 秋入学，8 月未报到剔除，9 月后可复核）；深研院（DIG）算北大

---

## 三、当前结果（2026-08-18 最新）

### 严格榜 Top10（当前在北大）
| # | 用户名 | 粉丝 | 当前身份 |
|---:|---|---:|---|
| 1 | PKUWilliamYang | 38 | 王选所助理教授 |
| 2 | Lingaaaaaaa | 16 | 深研院 DIG |
| 3 | zhwang4ai | 16 | 博士在读 |
| 4 | jiaruz2 | 14 | 深研院 DIG |
| 5 | YuchuanTian | 11 | 博士在读 |
| 6 | fairyang | 10 | ML System Lab |
| 7 | phython96 | 10 | 博士在读（兼 DeepSeek） |
| 8 | tyfeld | 10 | 深研院 DIG |
| 9 | feifeiobama | 9 | 博士在读 |
| 10 | BitStarWalkin | 8 | 深研院 DIG |

> 曾在前十但现不在：charlesCXK（232，DeepSeek）、XuehaiPan（45，DeepSeek）、TobiasLee（28，港大读博）、LanguageBind（208，模型账号非人）。

---

## 四、目录结构与文件功能

```
climber_pro2/
├── README.md                        # 本手册：思路史 + 方法论 + 文件清单 + 运行方法
├── DESIGN.md                        # 双项目协同设计方案（接口契约、目录重组、run_all 规划，待实施）
│
├── pipeline/                        # ① 代码：三个执行脚本（从本目录运行）
│   ├── pku_final.py                 #   P1 搜索：C1-C5 渠道采集 → 判定查表 → 宽松主榜 Top30
│   │                                #   输出 output/pku_final_report_<时间戳>.md；读写 data/ 下判定表与缓存
│   ├── fetch_network.py             #   P2 采集：抓严格 Top10 的 following/followers → 统计入/出/综合度
│   │                                #   → 写 db/pku_network.db + build/pku_network_data.js
│   │                                #   ⚠ 顶部 SEEDS 目前硬编码 10 人（DESIGN.md 规划改为读接口文件）
│   └── build_html.py                #   P2 展示：把 d3.min.js + 数据内嵌成自包含网页 → output/pku_network.html
│
├── data/                            # ② 共享数据：核心资产（P1 读写，P2 只读）
│   ├── verification_results.json    #   ★ 人工判定表 205 条：verdict + current_status + 证据 URL
│   │                                #   （项目最值钱资产：追加式维护，只增记录、只改单条，永不整体重写）
│   └── .final_cache.json            #   请求缓存（sha1(url) → 响应）。重跑命中即秒出；
│                                    #   删掉它 = 强制重新联网采集（约 5 分钟），用于刷新粉丝数等
│
├── db/                              # ③ 数据库（P2 输出，重跑覆盖，可随时重建）
│   └── pku_network.db               #   SQLite：nodes（172 节点）/ edges（211 边）两表，
│                                    #   含 in_degree / out_degree / total_degree 统计字段
│
├── build/                           # ④ 构建依赖与中间产物（P2）
│   ├── d3.min.js                    #   D3 v7 本地副本（279KB，内嵌进网页，网页因此可离线打开）
│   └── pku_network_data.js          #   网页数据中间文件（fetch_network.py 生成，build_html.py 消费）
│
├── output/                          # ⑤ 交付物（带时间戳，只增不改）
│   ├── top30_20260817-1935.md       #   宽松榜 Top30（首次 30 人合并版，历史存档）
│   ├── top10_current_20260818.md    #   严格榜交付：Top10 + 宽松 30 人全量当前状态标注表
│   ├── top10_strict_pku_20260818.md #   严格 Top10 纯名单（用户名+粉丝+身份）
│   ├── pku_network.html             #   自包含可视化网页：三榜单卡片 + 力导向网络图（326KB，可离线打开）
│   ├── pku_final_report_<时间戳>.md #   最近一次运行报告（pku_final.py 自动生成：主榜/待判定/排除/低粉）
│   └── archive/                     #   历史运行报告归档（8 份，每轮跑自动再生，可随时删）
│
└── .vscode/                         # VS Code 编辑器配置（Python 环境管理用 conda，不影响运行）
    └── settings.json
```

### 每个文件一句话功能
| 文件 | 功能 |
|---|---|
| `pipeline/pku_final.py` | P1 搜索主程序：四渠道采集 → 判定 → 宽松主榜报告 |
| `pipeline/fetch_network.py` | P2 采集：抓关注/粉丝网络 + 统计 + 建 SQLite |
| `pipeline/build_html.py` | P2 展示：生成自包含 D3 网页 |
| `data/verification_results.json` | 人工判定表（205 条）——榜单可信度的根基 |
| `data/.final_cache.json` | 网络请求缓存——决定重跑快慢 |
| `db/pku_network.db` | 关注网络数据库（nodes/edges + 度统计） |
| `build/d3.min.js` | 网页图表库（内嵌用） |
| `build/pku_network_data.js` | 网页数据中间文件 |
| `output/top30_*.md` | 宽松榜 Top30 存档 |
| `output/top10_current_*.md` | 严格榜 Top10 + 全量状态表（最完整交付） |
| `output/top10_strict_pku_*.md` | 严格 Top10 纯名单 |
| `output/pku_network.html` | 可视化网页（最终展示） |
| `output/pku_final_report_*.md` | 每轮运行报告 |
| `output/archive/` | 历史报告归档 |
| `DESIGN.md` | 双项目协同设计方案（待实施） |

---

## 五、运行方法

```bash
cd pipeline
python pku_final.py        # P1：搜索 Top30 宽松主榜 → output/pku_final_report_*.md
python fetch_network.py    # P2：抓网络+统计 → db/pku_network.db + build/pku_network_data.js
python build_html.py       # P2：生成网页 → output/pku_network.html
```

- 脚本基于自身位置自动解析项目根目录，从任何目录调用均可。
- 启用 C5 全量用户搜索（需登录 token）：
  ```bash
  export HF_TOKEN=hf_xxx   # Windows CMD: set HF_TOKEN=hf_xxx
  python pku_final.py
  ```
- 想刷新粉丝数/组织成员等实时数据：删除 `data/.final_cache.json` 再跑（会重新联网，约 5 分钟）。

---

## 六、常见问题

**Q：为什么 D 盘跑得飞快、C 盘第一次跑很慢？**
A：缓存。`data/.final_cache.json` 存了所有请求的响应，命中就直接本地返回；第一次跑没有缓存才真正联网。

**Q：为什么每次跑结果都一样？「旧池确认」是不是作弊？**
A：不是。每次跑**重新做的是搜索**（渠道重新采集，报告里的组织证据是这一轮实际抓到的）；
「旧池确认」指的是**判定结论复用**——"这人是不是北大"是人工核过的结论，存进判定表后每次查表，不必每次重新人工验证 199+ 人。渠道没捞到的人，即使判定表里有也不会进榜。

**Q：什么时候需要"从零"跑？**
A：删掉缓存 = 重新联网采集（要最新数据时）；怀疑某条判定错了 = 改判定表单条记录（如 ZrrSkywalker 修正）。
