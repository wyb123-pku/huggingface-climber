# HuggingFace 具身智能 Top10 — 项目全记录（原项目 README）

> **📦 仓库文件说明（开源整理时补充）**：本文是原始项目 `climber/` 的 README 全文，
> 记录具身智能榜单从构思到定稿的六轮迭代。开源整理后目录已重组：
> `crawl/`+`link/`+`web/` → `tools/embodied/`，`output/` → `outputs/embodied/`，
> `snapshot.db` → `data/snapshot.db`（gitignore），`data/pool.json` 入库为 `data/pool.json`。
> 文中提到的 `archive/` 旧实验脚本（fetch_pool.py、prescreen.py 等）与 `data/raw.json`、
> `data/pool_high.json` 等中间产物**未入库**，属历史过程文件；定稿版流水线入口是
> `tools/embodied/optimal_pipeline.py`。

# HuggingFace 具身智能 Top10 —— 项目全记录

> 从"搜关键词找 10 个火的项目"到"可复现、可自动化、每日刷新的榜单流水线"，
> 本 README 记录这个长时段任务从构思到完成的**思路变化**，以及最终**每个文件的执行方法与功能**。

---

## 一、任务目标

找出 HuggingFace 上**当下最火热**的 10 个具身智能（Embodied AI）项目，
交付每个项目的 **开源 GitHub 链接 + HuggingFace 链接**，整理进 SQLite 数据库并展示成网页。

**"最火热"的定稿口径**：当下热度 = 领域内相对热度（下载量 + likes + trendingScore 加权），
不把"新"当维度——没火起来的新项目不入选是特性而非缺陷。

---

## 二、思路演变史（8-14 → 8-18，六轮迭代）

### 阶段 ① 起点：朴素的"关键词枚举"

最初方案最简单直接：**枚举"具身智能"相关关键词**（robotics / manipulation / VLA / ...）,
调 HF API 搜索，把命中的模型拉出来排序。

讨论中很快发现它的缺陷，并引出两条关键情报：

- **HF 有 model / space / dataset 三个板块**，各有"今日排列"与 trending 多种排序；
- **Wayback Machine** 有这些榜单页的历史快照，可以还原历史热度曲线；
- GitHub 上也散落着项目信息。

**转折点（用户提出）**：与其大海捞针地枚举关键词，不如 **"先圈池后过滤"**——
卡一条线，把三板块里足够靠前的项目全部抓下来，再在池子里找具身智能项目。
于是第一版方法定型：关键词搜索找较新模型 + 跟踪两周每日快照统计热度，
补漏目标是那个真正的小子集——**"火了但没挂 robotics 标签"的项目**。

### 阶段 ② 第一次试跑：大量筛选错漏

按"四路抓取"执行了一遍（主池 robotics 标签 + 三板块总榜 trending 前 1000 + GitHub topic），
结果惨不忍睹：**unsloth / MiniMaxAI / Qwen 占满 Top10**（LLM 洪水），
大量关键词误报（stable-diffusion / BiomedBERT 子串命中），需要手工纠正几十处。

复盘时用户要求**报告每一步干了什么、遇到什么问题、怎么解决**，并回答三个尖锐问题：
1. 筛选错漏的根源是什么？
2. 题目提示用 LLM API 是不是有必须用的原因？
3. 抓到的几千条数据，标签（filter 与 pipeline_tag）到底是怎么打的？

### 阶段 ③ 根源分析：LLM 洪水与标签逻辑

- **错漏根源**：非具身 pipeline_tag 黑名单漏了 `image-text-to-text` / `conversational` /
  `any-to-any` 等 40 个——这些标签下全是 LLM/图像模型，混进具身候选池。
  补全黑名单后 LLM 洪水问题根治。
- **LLM API 的定位**：题目提示 LLM 是为了**语义判断**（判断一个项目是不是真具身智能）。
  但实验证明：语义判断力可以**"编译"成静态标签表 + 黑名单**，本地规则即可复现，
  不需要在线 LLM——这是后来简化的伏笔。

### 阶段 ④ 标签体系解剖 → 标签命中率分析 → 标签分级（方法论核心转折）

把几千条数据的标签全量统计了一遍，推理出 HF 的打标签逻辑，**把标签按实测精确率分级**：

| 级别 | 含义 | 处理方式 | 例子 |
|------|------|----------|------|
| **T1 高精确率** | 实测命中即 ≥80% 是具身项目 | 直接接受 | `robotics` / `lerobot` / `pi0` / `gr00t` / `imitation-learning` / `vision-language-action` / `diffusion-policy` |
| **T2 中精确率** | 需要再检查 pipeline_tag 确认 | 接受但加过滤 | `embodied-ai` / `physical-ai` / `robot-manipulation` 等 |
| **低精确率** | 命中率太低 | **弃用** | `flow-matching` / `world-model` / `act` / `navigation` |
| **非具身黑名单** | 40 个 pipeline_tag | 直接排除 | `image-text-to-text` / `conversational` / `any-to-any` 等 |

同时踩出三个关键坑（写死在代码注释里）：

- `datasets` / `spaces` 端点的 `pipeline_tag` 参数**不生效**（返回全站热门），必须用 `filter=robotics`；
- `imitation-learning` / `vision-language-action` 等是 **tag 而不是 pipeline_tag**，必须用 `filter=` 搜；
- 顶流具身项目（OpenVLA 全时 1742 万下载）也进不了 HF 总榜前 1000——
  **"火"是领域内相对火**，所以全站总榜做发现通道是白抓。

**结论**：标签无法全覆盖所有模型（用户问题的答案）→ 保留补漏通道：
三板块总榜 trending 前 1000 + GitHub topic 仅做"提名"（校验链接，不做发现）。

### 阶段 ⑤ 最优策略定稿（7 步流水线）

把上述结论固化成一条可复现的流水线：

```
增量抓取 24 标签 → 去重 → 竞争力过滤（下载量底线）
→ 语义过滤（T1/T2 + 黑名单）→ 用 snapshot.db 最新一日热度覆盖实时指标
→ 项目归并（LeRobot 全家桶 62 repo、GR00T 系列合成一个项目，防止被一家刷屏）
→ 综合分排序（0.30·log下载 + 0.25·log点赞 + 0.45·trending，纯 HF 口径无 GitHub★）
→ 打印 + 存 JSON + 与旧榜对比
```

核心设计原则（用户确认的定稿口径）：

- **人工先验只作用在"入口"（候选池资格）和"标尺"（权重）**，不作用在"出口"（排名）——
  所以榜单是数据定胜负，不是人拍脑袋。
- **trending 为什么越大越好**：trendingScore 是 HF 对"当下热度"的直接度量，
  代表一个项目正在被关注的速度，是"火"的时间维度。
- **LLM 不参与在线判断**：语义判断力全部编译成静态规则，保证可复现、零 API 成本。

### 阶段 ⑥ 反思与简化：去掉 GitHub★（纯 HF 口径）

多轮追问"是不是过度工程化"后，止损线原则浮出水面：
**一个改进值不值得做——不修会不会得出错误结论、错误能否一眼看出、维护成本是否持久。**

用户亲自把权重改成 `0.30 / 0.25 / 0.45 / 0.00`（**去掉 GitHub★**），
理由是"只看在 HuggingFace 火的"——GitHub★是 GitHub 的热度，不是 HF 的热度。
于是删掉了整个 GitHub★ 子系统（约 70 行死代码：别名表、快照字典、★查询函数），
**只保留 GitHub 链接作为交付刚需**。

副作用如实记录：去掉★后 trending 权重升至 0.45，脉冲噪声放大，
ACE-Data（下载仅 365）等小项目进榜——这是纯 HF 口径的代价，属于特性而非 bug。

### 阶段 ⑦ 最终交付：SQLite + 网页可视化 + 自动化

- 新增人工核验的**双链接表**（LINK_INFO，每条 GitHub 链接经 API 200 核验）
  与 `top10_projects` 表（PK = date+rank，每天追加历史榜单）；
- 从 SQLite 渲染**自包含网页** `projects.html`（Top10 大卡片 + 备选小卡片，
  双链接按钮、四项指标、描述、口径脚注），即"网络可视化展示"环节；
- 每日 03:00 自动化跑完整链路：快照 → 榜单 → 入库 → 渲染网页；
- 最后按职责重整目录：`crawl/`（爬取 Top10）、`link/`（搜索仓库与 GitHub 链接）、
  `web/`（制作网站）三块分开，旧实验归档。

### 思路变化一览

| 阶段 | 想法 | 为什么变 | 结论 |
|------|------|----------|------|
| ① | 关键词枚举 | 覆盖不全、大海捞针 | 先圈池后过滤 |
| ② | 四路抓取试跑 | 筛选错漏、LLM 洪水 | 需要根源分析 |
| ③ | 补黑名单 | 40 个非具身 pipeline_tag 混入 | 黑名单根治洪水 |
| ④ | 标签命中率分析 | 不知道哪些标签可信 | 标签分级 T1/T2/弃用 |
| ⑤ | 7 步最优流水线 | 把结论固化成可复现流程 | 人工先验只管入口和标尺 |
| ⑥ | 去 GitHub★ | 只看 HF 的热度，不要代码平台的 | 纯 HF 口径 0.30/0.25/0.45 |
| ⑦ | SQLite + 网页 + 自动化 | 交付与长期维护 | 三块职责分开 + 每日刷新 |

---

## 三、最终方法论（定稿口径速查）

1. **候选池** = 24 个 T1/T2 标签并集（models/spaces/datasets 三板块）+ 总榜 trending 补漏；
2. **过滤** = 竞争力底线 + T1/T2 语义接受 + 40 项非具身黑名单；
3. **热度** = snapshot.db 最新一日（downloads / likes / trendingScore）；
4. **归并** = org 前缀 + 三个特殊分支（lerobot 的 pi0/pi05 拆给 π0、openbmb 只收 robot/manip、
   nvidia/microsoft 按模型名拆）；
5. **打分** = min-max 归一化：`0.30·log(下载) + 0.25·log(likes) + 0.45·trending`（无 GitHub★）；
6. **输出** = Top10 + 备选 6，双链接人工核验，入 SQLite + 渲染网页。

---

## 四、文件执行方法与功能

### 目录结构

```
embodied_top10/（= d:\climber\，两处同步）
├── crawl\                      ① 爬取 Top10
│   ├── optimal_pipeline.py         主流水线：抓取→过滤→归并→打分→出榜
│   └── daily_snapshot.py           每日快照：热度入 SQLite + SPN 存档 Wayback
├── link\                       ② 搜索仓库与 GitHub 链接
│   └── build_projects_db.py        双链接核验表 → 写 top10_projects 表
├── web\                        ③ 制作网站
│   ├── make_projects_page.py       主展示页：SQLite → projects.html
│   └── make_leaderboard.py         旧版榜单页（兼容保留）→ leaderboard.html
├── data\
│   └── pool.json                  候选池基础数据（optimal_pipeline 只读）
├── output\                        全部产出：JSON / 两个网页 / 截图
├── docs\                          三份分析报告（思路阶段的沉淀）
│   ├── root_cause_analysis.md      筛选错漏根源分析
│   ├── process_report.md           第一次试跑全过程复盘
│   └── coverage_analysis.md        标签覆盖能力分析
├── archive\                       旧实验归档（不参与运行，详见其 README）
├── snapshot.db                    共享数据库（4 张表）
└── README.md                      本文档
```

**路径约定**：所有脚本的 `BASE` 都指向**项目根目录**（脚本在子目录里向上找一级），
`data/`、`output/`、`snapshot.db` 由三个子目录共享——拷走整个目录即可运行。

### ① crawl/ —— 爬取 Top10

**`crawl/optimal_pipeline.py`**（主流水线，对应 main() 的 [1]~[11] 步）

```
抓取/加载 → 去重 → 竞争力过滤 → 语义过滤 → 快照数据覆盖
→ 按项目归并 → 打分排序 → 打印 → 存 JSON → 与旧榜对比
```

- 抓 24 个标签（T1 直接要、T2 检查 pipeline_tag），增量更新，自动跳过已抓过的；
- 用 `snapshot.db` 最新一日覆盖实时指标（比 API 瞬时值更稳）；
- 输出 `output/optimal_top10.json`（含 top10 + alternates + 每项得分/指标/成员 repo 列表）。

```bash
python crawl/optimal_pipeline.py        # 需联网抓取，约几分钟
```

**`crawl/daily_snapshot.py`**（每日快照 + 历史存档）

- 抓候选池（robotics/lerobot/VLA/imitation-learning 标签并集 + 三板块总榜 trending）逐项热度，
  写入 `snapshot.db` 的 `snapshot` 表，每日一条 `(date, item_type, id)`；
- 把 3 个领域榜单页 + Top10 项目页 **SPN 双写 Wayback**（web.archive.org/save），
  从今天起逐日积累历史证据（目标 URL 用 `urllib.parse.quote(url, safe=":/")` 编码，UA 用 Mozilla/5.0）；
- 记录当日 Top10 指标到 `top10_daily` 表、存档结果到 `spn_log` 表。

```bash
python crawl/daily_snapshot.py          # 需联网，约几分钟
```

### ② link/ —— 搜索仓库与 GitHub 链接

**`link/build_projects_db.py`**（榜单 + 双链接 → SQLite）

- 读取 `output/optimal_top10.json` 的 Top10 + 备选 6；
- 合并脚本内人工核验的 **LINK_INFO 双链接表**（hf_url / github_url / 类别 / 描述 /
  github_status：verified / none / mirror，每条 GitHub 链接都经 API 200 校验，见注释里的核验日期）；
- 写入 `snapshot.db` 的 `top10_projects` 表，PK = `(date, rank)`——每天跑一次追加新一天，
  历史榜单留档。

```bash
python link/build_projects_db.py        # 纯本地，秒级完成
```

### ③ web/ —— 制作网站

**`web/make_projects_page.py`**（主展示页）

- 从 `top10_projects` 表**最新一天**读数据，渲染成自包含 HTML `output/projects.html`
  （无外部依赖、离线可开）；
- 网页含：Top10 大卡片（排名徽章金银铜、项目名、类别、描述、下载量/likes/trending/综合分、
  HF + GitHub 双链接按钮）+ 备选 6 小卡片 + 口径脚注（分数公式与权重）。

```bash
python web/make_projects_page.py        # 纯本地，秒级完成
```

**`web/make_leaderboard.py`**（旧版榜单页，兼容保留）

- 读 `output/top10.json` + `snapshot.db` 最新一日实时指标，生成 `output/leaderboard.html`。

```bash
python web/make_leaderboard.py          # 纯本地，秒级完成
```

### 数据库（snapshot.db，4 张表）

| 表 | 作用 | 关键字段 |
|----|------|----------|
| `snapshot` | 每日候选池热度快照（25386 行） | date, item_type, id, downloads, likes, trendingScore |
| `top10_daily` | 每日 Top10 指标留档 | date, rank, project, score |
| `spn_log` | Wayback 存档结果 | date, url, status |
| `top10_projects` | 榜单 + 双链接（网页数据源） | date, rank, project, category, hf_url, github_url, downloads, likes, trending, score, item_count, item_ids, desc, is_top10, github_status |

### 一键运行（全链路）

```bash
python crawl/daily_snapshot.py      # 1. 抓当日热度快照
python crawl/optimal_pipeline.py    # 2. 跑 Top10 榜单
python link/build_projects_db.py    # 3. 榜单 + 双链接入库
python web/make_projects_page.py    # 4. 渲染展示网页
python web/make_leaderboard.py      # 5. 渲染旧版榜单页
```

---

## 五、自动化

每日 **03:00** 自动执行 1~5（automation-1786708352797"HF具身智能每日热度快照与榜单"），
跑完用中文简报：快照条目数、今日 Top10 名单（含分数与双链接齐全度）、SPN 存档成功/失败数。

---

## 六、已知边界与教训

- **纯 HF 口径的代价**：trending 权重 0.45 会放大脉冲噪声（如 ACE-Data 下载仅 365 也能上榜）；
  若噪声过大，把 W_TR 降回 0.35、多余权重给 downloads 可压回。
- **LLM 不在线**：语义判断编译成静态规则，换"领域"（如从具身换到医学影像）需重写标签表，
  这是泛用性的边界——规则能复现，但规则本身需要人工先验。
- **历史热度只能看相对走势**：HF 2026 年改过下载口径，API 现值与 Wayback 快照
  downloadsAllTime 差约 200 倍，不可直接比。
- **ACE-Data 暂无公开 GitHub 仓库**：GitHub 链接标注 `none`，这是领域现状，不是流程漏项。
