# 标签覆盖度与外部平台搜索替代性分析

> **📦 仓库文件说明（开源整理时补充）**：本报告写于原始项目时期，文中提到的部分过程脚本
> （`fetch_pool.py`、`prescreen.py` 等）与中间数据（`data/raw.json`、`snapshot.db` 等）
> 属于历史过程产物，**未随仓库开源**。仓库中实际保留的是定稿版流水线（见 `tools/embodied/`）
> 与人工核验数据（见 `data/`）。方法论与结论仍然有效，按图索骥找不到文件时以本说明为准。

> 日期：2026-08-14
> 问题：117 个扩展标签能否完全覆盖所有 HF 模型？能否替代外部平台搜索（GitHub）？

> **⚠️ 口径更新说明（2026-08-17）**：本报告写于初版流水线时期，其中"取 GitHub★ 评分"相关结论
> 已过时——**当前定稿（08-17 起）综合分不含 GitHub★**（0.30·log下载 + 0.25·log点赞 + 0.45·trending），
> GitHub 仅保留**链接校验与交付**功能。下文涉及"取★评分"处均属初版做法，请以此为准。

---

## 一、结论先行

| 问题 | 回答 | 关键数据 |
|------|------|---------|
| 标签能覆盖所有 HF 模型吗？ | **不能完全覆盖，但能覆盖所有值得上榜的具身项目** | 962 个新项目被扩展标签捞出但不在原池中，其中 ~20 个是真正遗漏的具身项目 |
| 标签能替代外部平台搜索吗？ | **对"HF 项目发现"可以；对"链接校验"不能**（★评分已废弃，见下） | GitHub topic 搜索 354 条，352 条无 HF 对应，Top10 的 GitHub 链接 100% 是手工补充的 |

---

## 二、标签覆盖度分析

### 2.1 原池子（7 个标签）的覆盖率

| 信号来源 | 条目数 | 占比 |
|----------|--------|------|
| 扩展标签（117 个）命中 | 4,418 | 70% |
| 仅 pipeline_tag=robotics | 0 | 0%（robotics 在标签集内） |
| 仅名字沾领域关键词 | 38 | 0.6% |
| **完全无信号** | 1,796 | 28% |

1,796 条"完全无信号"条目全部来自三板块总榜 trending（all_models_trend 878 + all_spaces_trend 479 + all_datasets_trend 439）。

### 2.2 无信号条目里有真正的具身项目吗？

用 50+ 个宽松关键词（arm/grasp/pick/place/drone/prosthet/gait/gripper/trajectory 等）扫描 1,796 条无信号条目，找到 105 条宽松命中。

**逐条人工核验结果：105 条全部是假阳性。**

| 宽松关键词 | 命中数 | 实际含义 | 是具身吗 |
|-----------|--------|---------|---------|
| tool-use | 28 | LLM 工具调用（function calling），不是机器人工具使用 | 否 |
| 3d | 18 | 3D 图像生成（TRELLIS/Hunyuan3D/Pixal3D），不是 3D 空间感知 | 否 |
| stack | 8 | NLP 数据堆叠（stack-v3-train），不是机器人叠物 | 否 |
| scene | 7 | 图像场景生成，不是机器人场景理解 | 否 |
| warehouse | 3 | 数据仓库（data-warehouse），不是仓储机器人 | 否 |
| arm | 5 | 子串匹配（claude-fable 中的 "arm"），不是机械臂 | 否 |
| policy | 4 | 国际象棋策略（chess_transition_policy），不是机器人策略 | 否 |
| autonomous | 3 | 网络安全自主渗透测试，不是自主机器人 | 否 |
| quad | 2 | SQuAD 数据集，不是四足机器人 | 否 |
| imu | 1 | Vortex5 模型名中含 "imu" 子串 | 否 |

**结论：原 7 标签 + 名字关键词对实际具身项目的召回率接近 100%。** 1,796 条无信号条目中没有一个是真正的具身项目。

### 2.3 扩展标签实际调 API 测试：能捞到多少新项目？

用 22 个原池没用过的标签（manipulation/humanoid/diffusion-policy/flow-matching/world-model/embodied-ai/physical-ai/vla/pi0/gr00t 等）实际调 HF API：

| 标签 | 返回总数 | 新增（不在原池） | 备注 |
|------|---------|-----------------|------|
| manipulation | 100 | 41 | 混入 NSFW LLM（名字含 manipulation 子串） |
| humanoid | 100 | 82 | 大量非具身（embedding 模型名含 tremor-g1） |
| diffusion-policy | 100 | 60 | 真货多，但多为低下载量微调 |
| **flow-matching** | 100 | 86 | **几乎全是假阳性**：TTS/音乐/图像/视频生成都用 flow matching |
| **world-model** | 100 | 93 | **大量假阳性**：WebWorld（LLM web agent）、视频生成、游戏世界 |
| robot-learning | 100 | 74 | 真货多，多为 GR00T 微调 |
| act | 100 | 0 | 原池已覆盖（act 是高频短词，搜出来全在池里） |
| embodied-ai | 100 | 53 | 真货多（RynnBrain/Hy-Embodied-VLM/SpaceThinker） |
| physical-ai | 51 | 33 | 真货多（Cosmos-H-Surgical/Cosmos-Embed/asset-harvester） |
| vla | 100 | 13 | OpenVLA 微调变体（会被归并） |
| pi0 | 100 | 76 | pi0 微调变体（低下载量） |
| gr00t | 100 | 71 | GR00T 微调变体（低下载量） |
| bimanual | 100 | 62 | MolmoAct 微调变体 |
| teleoperation | 14 | 9 | 量少但真货 |
| dexterous | 0 | 0 | 无结果 |
| locomotion | 34 | 34 | 全新，但全是低下载量 RL |
| **navigation** | 100 | 81 | **大量假阳性**：与 RynnBrain 重叠，但 navigation 本身太宽泛 |
| behavior-cloning | 93 | 27 | 真货多但低下载量 |
| robot-manipulation | 35 | 20 | ProcVLM-2B（dl=1557）真货 |
| tactile | 48 | 40 | "tactus" embedding 假阳性多 |

**总计捞出 907 个新项目（不在原池中），其中 downloads>500 的有 93 个。**

### 2.4 93 个高下载量新项目的真假分类

逐条核验 93 个 downloads>500 的新项目：

| 分类 | 数量 | 典型案例 |
|------|------|---------|
| **真·具身项目（遗漏）** | ~20 | openvla 微调(4)、RynnBrain(5)、Cosmos-H-Surgical、Hy-Embodied-VLM、ProcVLM-2B、SpaceThinker、Generalist-IDM、Seed-AlfWorld、cosmos-robotics |
| **假阳性（flow-matching 标签）** | ~35 | ACE-Step(音乐)、Ideogram(图像)、AnimeGen(视频)、Freya-TTS、Supertonic、chatterbox、irodori、krea2、canter |
| **假阳性（world-model 标签）** | ~25 | Qwen-AgentWorld(LLM web agent ×10+)、WebWorld、AlayaWorld(视频)、omni-dreams(图像)、Overworld(游戏) |
| **假阳性（其他）** | ~13 | Mawdistical(NSFW)、tactus(embedding)、squad(数据集) |

### 2.5 20 个真正遗漏的具身项目分析

| 项目 | 下载量 | 标签 | 会被怎么处理 |
|------|--------|------|-------------|
| openvla-7b-finetuned-libero-spatial | 15,320 | vla, robotics | **归并进 OpenVLA**（已 Top10 #3） |
| openvla-7b-finetuned-libero-10 | 11,817 | vla, robotics | 同上 |
| openvla-7b-finetuned-libero-object | 6,771 | vla, robotics | 同上 |
| openvla-7b-finetuned-libero-goal | 6,041 | vla, robotics | 同上 |
| nvidia/Cosmos-H-Surgical | 12,814 | cosmos, surgical-robotics | **归并进 NVIDIA Cosmos 系列** |
| nvidia/Cosmos-Embed1-anomaly-detection | 9,390 | cosmos, physical-ai | 同上 |
| nvidia/asset-harvester | 1,390 | physical-ai, 3d-generation | 同上 |
| Alibaba-DAMO/RynnBrain-8B | 6,064 | embodied-ai, robotics | **新项目**，应进候选池 |
| Alibaba-DAMO/RynnBrain-2B | 2,148 | embodied-ai, robotics | 归并进 RynnBrain |
| Alibaba-DAMO/RynnBrain1.1-2B | 2,149 | embodied-ai, robotics | 同上 |
| Alibaba-DAMO/RynnBrain1.1-9B | 661 | embodied-ai, robotics | 同上 |
| tencent/Hy-Embodied-VLM-1.0 | 1,134 | embodied-ai | **新项目**，应进候选池 |
| ce-amtic/ProcVLM-2B | 1,557 | robot-manipulation, robotics | **新项目**，应进候选池 |
| remyxai/SpaceThinker-Qwen2.5VL-3B | 1,350 | embodied-ai | **新项目**，应进候选池 |
| vla-manan/cosmos-robotics | 1,257 | world-model, robotics | 可能归并进 Cosmos |
| apolo13x/Cosmos-Reason2-2B-GGUF | 1,131 | physical-ai | 可能归并进 Cosmos |
| open-world-agents/Generalist-IDM-1B | 530 | embodied-ai, vision-action | **新项目**，应进候选池 |
| Jinyang23/Seed-AlfWorld-3B | 639 | embodied-ai, agent | **新项目**（虚拟具身） |
| StanfordNeuroAILab/psi0_5 | 540 | world-model | **新项目**，应进候选池 |
| remyxai/SpaceQwen2.5-VL-3B-Instruct | 793 | embodied-ai | **新项目**，应进候选池 |

**关键发现：**
- 4 个 OpenVLA 微调 + 3 个 Cosmos 衍生会被归并进已有 Top10 项目 → 不影响排名
- **~7 个真正的新项目被遗漏**（RynnBrain/Hy-Embodied-VLM/ProcVLM/SpaceThinker/Generalist-IDM/Seed-AlfWorld/psi0）
- 这些新项目的下载量最高 6,064（RynnBrain-8B），远低于 Top10 门槛（~24k）
- 但如果进候选池，RynnBrain/Hy-Embodied-VLM 可能进 Top25

### 2.6 标签覆盖的根本局限

| 局限 | 原因 | 影响 |
|------|------|------|
| **新项目无标签** | 刚上传的项目还没打标签 | trending 安全网兜住 |
| **标签歧义** | flow-matching/world-model/navigation 同时被非具身项目使用 | 带来 78% 假阳性噪音 |
| **标签空间无限增长** | 用户自由填 tag，6964+ 种且持续增长 | 无法穷举所有标签 |
| **同义变体** | lerobot/LeRobot、vla/VLA、gr00t/groot | 需要归并规则 |
| **pipeline_tag 歧义** | VLA 被标为 image-text-to-text | 需要 LLM 语义判断 |

---

## 三、GitHub 外部搜索的替代性分析

### 3.1 GitHub topic 搜索的实际贡献

| 指标 | 数值 |
|------|------|
| GitHub topic 搜索总条目 | 354 |
| 4 个 topic：embodied-ai / robot-learning / imitation-learning / manipulation | 100 + 0 + 100 + 0 = 200 有效 |
| 在 HF 有对应条目（同名或 homepage 指向 HF） | **2** |
| **仅 GitHub 存在（HF 无对应）** | **352** |

### 3.2 GitHub only 的 352 个项目是什么？

按 stars 排序的高星项目：

| GitHub repo | Stars | 性质 | 有 HF 对应吗 |
|-------------|-------|------|-------------|
| TianxingChen/Embodied-AI-Guide | 15,433 | 教程/指南 | 无 |
| datawhalechina/easy-rl | 14,544 | RL 教材 | 无 |
| carla-simulator/carla | 14,295 | 仿真器 | 无 |
| RLinf/RLinf | 4,533 | RL 基础设施 | 无 |
| dora-rs/dora | 3,870 | 机器人中间件 | 无 |
| huangjunsen0406/py-xiaozhi | 3,441 | IoT 设备 | 无 |
| EvolvingLMMs-Lab/Otter | 3,433 | VLM（非专门具身） | 无 |
| thu-ml/tianshou | 10,926 | RL 库 | 无 |
| MarkFzp/mobile-aloha | 4,459 | 硬件方案 | 无 |
| MarkFzp/act-plus-plus | 3,656 | ACT 改进 | 无 |

**这些都是 GitHub 原生项目——框架、教材、仿真器、硬件方案——它们不在 HF 上有模型卡片。**

### 3.3 Top10 的 GitHub 链接来源

| 排名 | 项目 | GitHub repo | 来源 |
|------|------|-------------|------|
| #1 | LeRobot | huggingface/lerobot | **手工补充**（不在 topic 搜索结果中） |
| #2 | GR00T-N1 | NVIDIA/Isaac-GR00T | **手工补充** |
| #3 | OpenVLA | openvla/openvla | **手工补充** |
| #4 | π0 | allenzren/open-pi-zero | **手工补充**（官方 repo 不存在） |
| #5 | Alpamayo | NVIDIA/Isaac-GR00T | **手工补充**（与 GR00T 共用 repo） |
| #6 | MolmoAct2 | allenai/MolmoAct | **手工补充** |
| #7 | Magma-8B | microsoft/Magma | **手工补充** |
| #8-10 | ABC-130k/xperience-10m/AgiBot World | — | **无 GitHub 链接** |

**Top10 的 GitHub 链接 100% 是手工核验时补充的，没有一条来自 topic 搜索。**

### 3.4 GitHub 在流水线中的真实角色

| 角色 | 是否可被标签替代 | 说明 |
|------|-----------------|------|
| **HF 项目发现** | ✅ 可以替代 | topic 搜索 352/354 无 HF 对应，0 个进 Top10 |
| **取 GitHub★计入综合分** | ~~❌ 不可替代~~ | 初版用 w4·log(★+1) 需要 GitHub API；**08-17 起★已移除出分**，此角色已废弃 |
| **GitHub 链接校验** | ❌ 不可替代 | 需要确认 org/repo 是否存在（如 pi0 官方 repo 不存在）——当前保留的唯一 GitHub 功能 |
| **发现 GitHub-only 项目** | ⚠️ 有价值但不影响 Top10 | 这些是框架/仿真器/教材，不是 HF 模型 |

---

## 四、为什么不能"只靠标签"

### 4.1 标签是"拉"机制，有天然盲区

```
标签搜索（pull）          trending（push）           GitHub（cross-ref）
     ↓                        ↓                        ↓
找到已正确标注的项目       找到正在火的项目           找到 GitHub 上的项目
但漏掉：                   但带来：                  但：
- 新上传未标注             - 96% 非具身噪音          - 99% 无 HF 对应
- 标注歧义的项目           - 需要 LLM 过滤           - 主要是框架/仿真器
- 用了未知标签的项目       - 但能捞到"火了但没标签"  - 用于链接校验（★评分已废弃）
```

### 4.2 最优策略：三层 + 本地规则（定稿版，08-17 起）

| 层 | 机制 | 覆盖率 | 噪音率 | 不可替代的作用 |
|----|------|--------|--------|---------------|
| 1. 标签搜索 | 24 个实测标签（T1/T2）× 3 端点 | ~90% | ~30%（歧义标签） | 广撒网，找已标注项目 |
| 2. trending | 三板块总榜 top1000 | ~10% 额外 | ~96% | 补漏，捞未标注的火项目 |
| 3. 本地规则 | T1/T2 接受 + 40 项黑名单（原 LLM judge 的语义判断力已编译为静态规则） | — | — | 过滤噪音，零 API 成本、可复现 |
| 4. GitHub | 人工核验链接表 LINK_INFO | 0% 额外 | — | 链接校验 + 交付（★评分 08-17 起废弃） |

### 4.3 标签搜索自身的改进方向

当前 117 标签的问题不在"数量不够"，而在**质量参差不齐**：

| 标签类型 | 示例 | 精确率 | 建议 |
|----------|------|--------|------|
| 高精确率 | robotics, lerobot, openvla, pi0, gr00t, smolvla | >95% | 核心层，必搜 |
| 中精确率 | manipulation, humanoid, teleoperation, bimanual, behavior-cloning | ~70% | 补漏层，搜后 LLM 过滤 |
| **低精确率** | **flow-matching, world-model, navigation, act, tactile** | **<30%** | **要么不搜，要么必须 LLM 过滤** |
| 死标签 | dexterous, mobile-manipulation | 0 结果 | 删除 |

---

## 五、最终回答

### Q1: 117 个标签能完全覆盖所有 HF 模型吗？

**不能，但差距比想象中小。**

- 对"真正值得上榜的具身项目"：覆盖率 ~95%（遗漏 ~7 个新项目，但下载量均 <7k，不影响 Top10）
- 对"所有带任何领域标签的模型"：覆盖率 ~70%（剩余 28% 是 trending 带来的噪音）
- 根本局限：标签歧义（flow-matching/world-model）、新项目无标签、标签空间无限增长

### Q2: 标签能替代外部平台搜索吗？

**分情况：**

| 外部搜索的作用 | 能否被标签替代 |
|---------------|---------------|
| 发现 HF 上的具身项目 | ✅ **能**。GitHub topic 搜索对 HF 项目发现的贡献为 0 |
| 取 GitHub★评分 | ❌ ~~不能~~。初版需要 GitHub API；**08-17 起★已移除出分，此作用废弃** |
| 校验 GitHub 链接 | ❌ **不能**。需要确认 repo 存在性（当前保留的唯一作用） |
| 发现 GitHub-only 项目 | ⚠️ **不需要替代**。这些是框架/仿真器，不在 HF 榜单范围内 |

### Q3: 那还需要什么？

**标签 + trending + 本地规则三件套**（定稿版，08-17 起）：

1. **标签搜索**（24 个实测高精确率标签，分 T1/T2 两层）→ 找已标注项目
2. **trending 补漏**（三板块总榜 top1000）→ 捞未标注的火项目
3. **本地语义规则**（T1/T2 + 40 项非具身黑名单）→ 过滤噪音，替代 LLM judge（语义判断力已编译成静态规则）

GitHub 只保留一个功能：链接校验 + 交付。不需要用 GitHub topic 做 HF 项目发现，也不再用★评分。

### Q4: 被遗漏的 7 个新项目怎么处理？

| 项目 | 下载量 | 建议 |
|------|--------|------|
| Alibaba-DAMO/RynnBrain-8B | 6,064 | 加入候选池，可能进 Top25 |
| tencent/Hy-Embodied-VLM-1.0 | 1,134 | 加入候选池 |
| ce-amtic/ProcVLM-2B | 1,557 | 加入候选池 |
| remyxai/SpaceThinker | 1,350 | 加入候选池 |
| open-world-agents/Generalist-IDM-1B | 530 | 加入候选池 |
| Jinyang23/Seed-AlfWorld-3B | 639 | 加入候选池（虚拟具身） |
| StanfordNeuroAILab/psi0_5 | 540 | 加入候选池 |

→ 应在 fetch_pool.py 中增加 `embodied-ai`、`physical-ai`、`robot-manipulation` 三个标签的搜索（精确率最高），同时删除 `dexterous`、`mobile-manipulation`（0 结果）。
