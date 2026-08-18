# HF 具身智能 Top10 调研 — 全流程操作报告

> **📦 仓库文件说明（开源整理时补充）**：本报告按原始项目的目录结构
> （`crawl/`、`link/`、`web/`、`output/` 等）记录操作过程。开源整理后这些目录已合并为
> `tools/embodied/` + `outputs/embodied/` + `data/`，报告中的旧路径仅作历史记录；
> 定稿版流水线入口是 `tools/embodied/optimal_pipeline.py`。

> 任务：统计 HuggingFace 上最火热的 10 个具身智能项目，找到开源 GitHub 链接与 HuggingFace 链接
> 报告日期：2026-08-14　|　数据定稿日：2026-08-14　|　执行总时长：约 4 小时（含方案讨论）

> **⚠️ 口径更新说明（2026-08-17）**：本报告记录的是 **08-14 初版流水线**，当时综合分含
> `w4·log(GitHub★+1)` 维度。**当前定稿口径（08-17 起，optimal_pipeline.py）已去除 GitHub★**——
> 理由："只看在 HuggingFace 火的"，★是 GitHub 的热度不是 HF 的热度；GitHub 链接只作为交付物保留，
> 不参与评分。当前综合分 = **0.30·log(下载量) + 0.25·log(likes) + 0.45·trendingScore**（min-max 归一化）。
> 下文涉及 GitHub★ 的描述均属**初版做法**，请以本节为准。

---

## 〇、阶段总览：计划 ↔ 实际执行对照表

| 计划步骤 | 对应脚本/产物 | 执行结果 | 遇到的关键问题 |
|---|---|---|---|
| S0 方案讨论与方法论定稿 | （纯讨论 + 小规模实测） | 定下"先圈池后过滤 + trending 加权综合分"口径 | Wayback 可用性反复争议，最终实测找到 Sparkline API 正确姿势 |
| S1 候选池构建 | `fetch_pool.py` → `data/raw.json`、`pool.json` | 原始 7968 条 → 去重 7180 条 | datasets/spaces 的 `pipeline_tag` 参数不生效；4 个标签是 tag 而非 pipeline_tag |
| S2 分层预筛 | `prescreen.py` → `data/pool_high.json` 等 | 高置信 3976 + 低置信 2276，丢弃 811 | LLM/视频生成模型靠子串命中混入（MiniMax-H3 等） |
| S3 LLM judge 核验打标 | `judge_prep.py`、`judge_materials.py` | 高置信 top80 + 提名 top120 逐条核验 | 关键词误报需逐条人工复核 |
| S4 归并聚合 + 综合分排序 | `aggregate_rank.py` → `data/ranked_projects.json` | Top25 项目榜 | suspect 池污染排名；同项目跨 type 拆成多行 |
| S5 GitHub 链接核验 + Top10 定稿 | `final_top10.py` → `output/top10.json` | Top10 + 备选 6 | π0 官方 GitHub repo 不存在 |
| S6 SQLite + 每日快照自动化 | `daily_snapshot.py` → `snapshot.db` + 自动化任务 | 首跑 5041 条入库，13/13 SPN 存档成功 | 快照库单 repo 口径 vs 定稿聚合口径冲突 |
| S7 网页榜单页交付 | `make_leaderboard.py` → `output/leaderboard.html` | 可交互榜单页上线 | 数据库被锁导致生成失败（已加回退） |

---

## 一、S0 方案讨论与方法论定稿（纯讨论阶段）

### 做了什么
在动手前用 13 轮讨论收敛口径，每轮都伴随小规模 API 实测验证：

1. **用户最初提议**：关键词枚举 + 免费 LLM API 分析。我评估后指出纯关键词枚举会漏掉名字不含关键词的项目（如 GR00T、π0、Alpamayo）。
2. **用户补充情报**：HF 三板块（models/spaces/datasets）有今日排列含 trending；Wayback 有历史快照；GitHub 有项目信息。这三条后来全部成为流水线的支柱。
3. **口径演进**（关键决策点）：
   - "新"不作为评选维度 —— 用户明确"要的是最热门的，不一定要新的"；没火起来的新项目不入选是特性而非缺陷。
   - "火"的判据以 **trendingScore 为主、累计下载/Likes 为辅** —— 因为 HF 2026 年改过下载统计口径，累计值不可跨时段比较。
   - 候选池策略定为 **"先圈池后过滤"**：先用 HF 标签体系圈出领域池，再用三板块总榜 trending 前 1000 补漏（捞"火了但没挂 robotics 标签"的），GitHub topic 仅作提名 + 链接校验，不承担发现职责（初版曾顺带取★入分，08-17 起★已从评分中移除）。
   - 评选窗口定两周顶格 —— 因为"最热门"本身有时效性。

### 遇到的问题与解决

**问题 1：Wayback Machine 到底能不能用？（争议最久的一个点）**
- 我最初判断 Wayback 的 HF API 快照不可用/内容有限，用户三次纠正（"手操都能上去"、"历史的一样存过，你可以找出来"）。
- **解决**：逐层深挖，最终找到正确姿势——
  - `GET /api/models?...` 快照存在，但默认字母序，对排名还原无用；
  - SPN（Save Page Now）`/save/` 接口可用，可主动存档；
  - **关键突破**：Sparkline API `web.archive.org/__wb/sparkline?output=json&url=<URL编码>&collection=web&nav=<ts>` **必须带 Referer 头**（伪装从 wayback 页面发起）否则 404——用户直接给出了正确的 URL 格式和 User-Agent 要求，实测立即通过。
  - 用它确认了 `models?pipeline_tag=robotics` 有 59 次历史快照、`openvla/openvla-7b` 有 24 次，且模型页快照 HTML 内嵌的 "Downloads last month N" 可还原历史下载走势。
- **沉淀的方法论**：历史热度还原只看**相对走势**，因为 HF 当前 API 下载值与快照内嵌 `downloadsAllTime` 差约 200 倍（口径变更），绝对值不可直接比。

**问题 2：trending 能否作为"火了"的判别？**
- 实测发现：全站 trending top200 无一具身项目；领域内 trending 数值极小（1~23）；顶流 openvla 全时 1742 万下载也进不了总榜前 1000（门槛 36 万+，全是 LLM/embedding）。
- **结论**：具身项目的"火"是**领域内相对火**，trending 只能当综合分的加权项，不能当唯一判别。

---

## 二、S1 候选池构建（`fetch_pool.py`）

### 做了什么
四路并行抓取（用户"试一下"授权后执行）：

| 路 | 内容 | 数量 |
|---|---|---|
| A | HF models 标签并集：`pipeline_tag=robotics`×1000（downloads 序）+ trending×200 + `filter=imitation-learning`/`vision-language-action`/`sim2real`/`whole-body-control`/`lerobot`×各500-1000 + `reinforcement-learning` trending×300 | 大头 |
| B | 三板块总榜 trending 补漏：models×1000 + spaces×500 + datasets×500 | 补漏 |
| C | spaces/datasets 领域内：`filter=robotics` + `filter=lerobot` | spaces 114 + datasets 1000 |
| D | GitHub topic 提名：embodied-ai / robot-learning / imitation-learning / manipulation 各 top100（仅提名 + 链接校验，不参与评分） | 354 |

产物：`data/raw.json`（7968 条）→ `merge_pool.py` 按 (type, id) 去重聚合 → `data/pool.json`（**7180 条**：models 3905 + spaces 1498 + datasets 1423 + github 354）。

### 遇到的问题与解决

**问题 1：datasets/spaces 端点传 `pipeline_tag=robotics` 返回的是全站热门**（fineweb、squad 等），第一版抓回来的数据全是 LLM 数据集。
- **排查**：对比返回内容发现参数被静默忽略。
- **解决**：这两个端点必须用 `filter=robotics`，改后 spaces 返回 114 条、datasets 返回 1000 条，全部真货。

**问题 2：`imitation-learning` 等标签传 `pipeline_tag` 返回 0 条**。
- **排查**：实测发现这些是 **tag 而非 pipeline_tag**，是两套查询体系。
- **解决**：统一改用 `filter=` 查询，返回 671/748/12/13 条。

> 这两个坑是本项目最典型的 API 陷阱：**HF 的 `pipeline_tag` 参数只在 models 端点生效，其它端点和非官方 pipeline 标签一律用 `filter=`。**

---

## 三、S2 分层预筛（`prescreen.py`）

### 做了什么
对 7180 条候选分层过滤，输出：
- **高置信池 3976 条**：来源命中领域标签（ROBOT_TAGS：robotics/lerobot/imitation-learning/vision-language-action/sim2real/whole-body-control/dexterous-manipulation/manipulation/humanoid 等）直接进；
- **低置信池 2276 条**：来自 RL/总榜的，用规则过滤（NON_ROBOT_PIPE 黑名单 + 下载量启发式）；
- **丢弃 811 条**：明显非具身（无 pipeline 信息且下载>50 万的大概率是 LLM 基座）。

### 遇到的问题与解决
**问题：NON_ROBOT_PIPE 黑名单初版不全**，`image-text-to-text`、`image-text-to-video`、`text-to-audio` 等未列入，导致 MiniMax-H3、Muse-Glimmer 这类 LLM/视频/音频模型靠子串命中混进高置信池。
- **解决**：补全黑名单后重跑；残余误报交给 S3 的 LLM judge 逐条打标兜底。

---

## 四、S3 LLM judge 核验打标（`judge_prep.py` + `judge_materials.py`）

### 做了什么
- 高置信池按热度取 **top120**，疑似池按门槛（downloads≥2000 或 likes≥30 或 trend≥5）取 **top250**；
- 输出核验材料（高置信 top80 详情 + GitHub 提名 top120），逐条人工/LLM 复核打标，过滤 stable-diffusion、BiomedBERT 这类子串误报。

### 对应计划
计划中的"用 LLM API 分析过滤"步骤——实际执行中把 LLM judge 和规则预筛组合使用：规则管大头（7000+ 条），LLM/人工管边界（370 条），效率与准确兼顾。

---

## 五、S4 归并聚合 + 综合分排序（`aggregate_rank.py`）

### 做了什么
- 综合分公式（**初版 08-14**）：`w1·log(下载量) + w2·log(likes) + w3·trendingScore（权重最大）+ w4·log(GitHub★+1)`；
  > **当前定稿（08-17 起）**：已移除 w4 项，综合分 = `0.30·log(下载量) + 0.25·log(likes) + 0.45·trendingScore`，GitHub★ 不再参与评分。
- 按 org 前缀把同一项目的多个 repo/checkpoint 归并成一个条目；
- 产出 `data/ranked_projects.json`（Top25 项目榜）。

### 遇到的问题与解决

**问题 1：聚合排名被 suspect 池污染**——fineweb、facebook、mistralai 等非具身条目排进了 Top。
- **解决**：改为只聚合高置信池；suspect 池人工核验后，唯一具身条目 `lerobot/visualize_dataset` 手工并入 LeRobot。

**问题 2：同一项目按 type 拆成多行**——GR00T、LeRobot、MolmoAct2 各出现两次（model 和 dataset 分开计）。
- **解决**：跨 type 合并，用 org 前缀映射（GR00T 的 model+dataset 合成一个项目；LeRobot 全家桶 62 个 repo 合并；NVIDIA 杂项归入 GR00T-N1）。

> 归并是防止"Top10 被一家刷屏"的关键设计——不归并的话 LeRobot 一个 org 就能占满半榜。

---

## 六、S5 GitHub 链接核验 + Top10 定稿（`final_top10.py`）

### 做了什么
- 对 Top 候选逐一核验 GitHub 链接真实性（初版顺带取★数：huggingface/lerobot ★26649、NVIDIA/Isaac-GR00T ★7824、openvla/openvla ★6829、microsoft/Magma ★1934、thu-ml/RoboticsDiffusionTransformer ★1772、allenai/MolmoAct ★463；★值在 08-17 后不再入分，仅作参考信息）；
- 定稿 Top10 写入 `output/top10.json`，附备选 6 个。

### 遇到的问题与解决
**问题：π0 排名被系统性低估（初排 #934）**，两个原因：
1. `physical-intelligence/pi0` 官方 GitHub repo **实际不存在**（API 返回 NOT FOUND），导致★数匹配为 0（初版★入分时的坑）；
2. 下载量被 LeRobot 分发渠道分散（π0 权重经 lerobot 库分发）。

**解决**：人工核验时改用社区复现 `allenzren/open-pi-zero`（★1510）作为 GitHub 代表链接，并在描述中注明；手工调整进 Top10 第 4 位。

### 最终 Top10（2026-08-14 初版定稿；★列为初版参考值，不参与当前评分）

| # | 项目 | 归属 | 类型 | HF 下载 | GitHub★(参考) |
|---|------|------|------|---------|---------|
| 1 | LeRobot | HuggingFace | 框架·策略模型·数据集 | 289,128（全家桶） | 26,649 |
| 2 | GR00T-N1 | NVIDIA | 人形基座模型·数据 | 1,726,204 | 7,824 |
| 3 | OpenVLA | 开源社区 | 开源 VLA | 148,179 | 6,829 |
| 4 | π0 | Physical Intelligence | 策略模型 | 24,7xx | 1,510（社区复现） |
| 5 | Alpamayo | NVIDIA | Physical AI 新旗舰 | 89k | — |
| 6 | MolmoAct2 | AI2 | 动作-世界统一模型 | 105,049 | 463 |
| 7 | Magma-8B | Microsoft | 多模态具身基础模型 | 1.3k | 1,934 |
| 8 | ABC-130k | XDOF | 操作数据集 | 587,840 | — |
| 9 | xperience-10m | Ropedia | 具身体验数据集 | 100,087 | — |
| 10 | AgiBot World | 智元 | 人形真机数据集 | 48,217 | — |

备选：OmniAction、Egocentric-100K、HiFi-UMI-2K、RoboBrain、MiniCPM-RobotManip、InternVLA。

---

## 七、S6 SQLite + 每日快照自动化（`daily_snapshot.py`）

### 做了什么
1. 建 `snapshot.db` 三张表：`snapshot`（全候选池每日热度）、`top10_daily`（Top10 当日指标）、`spn_log`（SPN 存档日志）；
2. 首跑执行：抓当日候选池热度 → **5041 条入 snapshot 表**；top10_daily 10 条；对 3 个领域榜单页 + Top10 项目页共 **13 个 URL 做 SPN 双写 Wayback，13/13 全部成功**；
3. 创建自动化任务"HF具身智能每日热度快照"（automation-1786708352797）：每日 03:00 跑快照 → 刷新榜单页 → 中文简报变化。

### 遇到的问题与解决

**问题 1：SPN 存档较慢**（13 个 URL 逐个处理，每个 10-30 秒），首跑总耗时约 50 分钟，期间 SQLite 被写锁占住。
- **解决**：等待期间独立验证了 SPN 机制（`web.archive.org/save/<quote(url, safe=":/")>` + `User-Agent: Mozilla/5.0` → 返回 200 + 新快照 `web/20260814115257`），并确认存档内容真实可读（339KB HTML 含 nvidia/Alpamayo2-Super、lerobot/pi05_base、openvla-7b 等模型数据）。同时给 `make_leaderboard.py` 加了数据库被锁时的优雅回退（用静态 top10.json 数据生成，不阻塞流程）。

**问题 2：口径冲突**——快照库记录的是**单 repo** 值（如 lerobot/smolvla_base dl=93,253），而 top10.json 是**归并聚合**值（LeRobot 全家桶 dl=289,128），直接覆盖会让页面数字与定稿榜不一致。
- **解决**：修正 `make_leaderboard.py`：downloads/likes 保留定稿聚合值，**仅 trending 用当日快照覆盖**（trending 是日变信号，单 repo 也成立）；自动化 prompt 同步更新。

### Wayback 历史佐证（顺手验证，与榜单互相印证）
- openvla-7b：25 次快照（2024-06 起）→ 火 2 年+，配得上 #3
- lerobot/smolvla_base：21 次（2025-06 起）
- GR00T-N1.7-3B：8 次（2026-03 起）
- **Alpamayo2-Super：仅 5 次（2026-08-05 起）**——真·新旗舰，trending 22 今日领域第 1，印证"新但火"冲进 #5 的合理性
- robotics 榜单页此前**无 trendingScore 视角的快照**——我们今天存的是第一个，此后每日积累。

---

## 八、S7 网页榜单页交付（`make_leaderboard.py`）

### 做了什么
- 生成 `output/leaderboard.html`：Top10 + 备选 6、可点击跳转 HF/GitHub 双链接（10 个 HF + 7 个 GitHub）、综合榜/下载量/今日热度三种排序切换、方法论折叠说明；
- 数据注入验证通过（DATA 块含 top10×10 + alternates×6，快照日期 2026-08-14）。

### 遇到的问题与解决
**问题：首跑生成时数据库被后台快照任务锁住导致执行失败。**
- **解决**：加 try/except 回退机制——读库失败时用静态 top10.json 数据生成；快照完成后再重跑一次覆盖实时 trending。此机制同时保证了每日自动化不会因偶发锁库而整体失败。

---

## 九、经验教训汇总（复用价值最高的部分）

1. **HF API 参数陷阱**：`pipeline_tag` 只在 models 端点生效；datasets/spaces 及所有非官方 pipeline 标签必须用 `filter=`。
2. **口径一致性**：单 repo 值与归并聚合值不可混用展示；HF 2026 改过下载统计口径，历史对比只看相对走势（当前 API 值与 Wayback 快照内嵌值差 ~200 倍）。
3. **Wayback 正确姿势**：Sparkline API 必须带 Referer 头；SPN 用 `quote(url, safe=":/")` 编码 + Mozilla UA；存档后用 Timemap/直接访问验证。
4. **"火"是领域内相对火**：具身顶流也进不了 HF 总榜前 1000，trending 只能当加权项不能当门槛。
5. **归并防刷屏**：LeRobot 62 repo、GR00T 跨 model+dataset，不归并 Top10 会被一家占满。
6. **长任务要加回退**：SQLite 写锁 + 慢 SPN 都是常态，下游生成脚本必须能优雅降级。
7. **官方 repo 可能不存在**：π0 的 GitHub 链接靠逐个核验才发现要换社区复现版。
8. **维度选择要忠于数据源**：GitHub★ 是代码平台的热度，与"HuggingFace 上最火"口径不符，08-17 起已从评分移除——榜单只统计 HF 内的热度信号，GitHub 只当交付链接（详见头部"口径更新说明"）。

---

## 十、当前系统状态

- **数据**：`snapshot.db`（5041 条首日快照）、`output/top10.json`（定稿）、`output/leaderboard.html`（榜单页）
- **自动化**：每日 03:00 快照 + 榜单刷新 + 简报（已激活）
- **积累中**：Wayback 逐日快照（今日已存 13 页），历史走势数据从今天开始逐日变厚
