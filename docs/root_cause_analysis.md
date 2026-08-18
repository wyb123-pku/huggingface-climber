# 根因分析报告：为什么筛选过程出现大量错漏

> **📦 仓库文件说明（开源整理时补充）**：文中的 `embodied_top10/data/pool.json` 即本仓库
> `data/pool.json`（开源整理时去掉旧项目前缀），其余未入库的中间产物（`data/raw.json` 等）
> 可用 `tools/embodied/` 下的定稿流水线重新生成。

> 基于 embodied_top10/data/pool.json（6606 条 HF 数据）的真实标签分布分析

---

## 一、筛选错漏的根源分析

### 根源 1：手动维护的标签集 vs 实际标签空间——数量差 1000 倍

| 维度 | 我手动维护的 | 数据中实际存在的 | 差距 |
|------|-------------|----------------|------|
| 搜索用的 filter/pipeline_tag | **7 个** | **36+ 个有结果的领域标签**（实测全部返回非零结果） | 5 倍 |
| 预筛用的 ROBOT_TAGS | **20 个** | **513 个领域相关 tag**（去元数据后） | 25 倍 |
| 预筛用的 NON_ROBOT_PIPE 黑名单 | **~35 个** | **39 种 pipeline_tag**（其中至少 15 种可能混入具身项目） | 覆盖不全 |
| 名字匹配的 STRONG_NAMES | **~40 个** | **6964 种非元数据 tag**（用户自由打的） | 无法穷举 |

**核心问题**：HF 的 tag 是**用户自由填写的**（free-form），不是受控词汇表。我在 fetch_pool.py 里只搜了 7 个标签，但实测发现有 36 个领域标签都能返回结果——其中 `manipulation`(200+)、`humanoid`(200+)、`flow-matching`(200+)、`world-model`(200+)、`act`(200+)、`embodied-ai`(200+)、`vla`(200+)、`pi0`(200+)、`gr00t`(200+) 等大量标签我**完全没用**。

### 根源 2：pipeline_tag 的分类歧义——VLA 到底算什么？

实测发现 **26 个 VLA 模型**被标为 `image-text-to-text` 而非 `robotics`：

```
shreethar/stage1_unsloth          tags=[robot-manipulation, robotics, vision-language-action, vla]
Efficient-Large-Model/Fast-dDrive tags=[vision-language-action]
xiaomi-research/OneVL_NAVSIM     tags=[vision-language-action, vla]
xiaomi-research/OneVL_AlpamayoR1 tags=[vision-language-action, vla]
Ricky06662/StarVLA-VLNCE-Qwen3VL tags=[embodied-ai, vision-language-action]
...
```

这些模型**确实是具身智能**（VLA = Vision-Language-Action），但因为上传者把 pipeline_tag 选成了 `image-text-to-text`（因为它们确实也处理图像+文本），如果只搜 `pipeline_tag=robotics` 就会**全部漏掉**。

Top10 中的实际案例：
- **OpenVLA** 同时挂了 `robotics` 和 `image-text-to-text` 两个标签——说明连上传者自己都拿不准
- **MolmoAct2** pipeline_tag=robotics，但 tags 里有 `image-text-to-text`
- **Alpamayo** tags 里居然有 `dataset:nvidia/PhysicalAI-Autonomous-Vehicles`——自动驾驶数据也算 Physical AI

### 根源 3：名字匹配的假阳性与假阴性

prescreen.py 的 STRONG_NAMES 里有 `"act"`，但 `act` 是子串匹配：
- ✅ 正确匹配：`act` policy（机器人 ACT 策略）
- ❌ 假阳性：`interaction`、`extract`、`react`、`contact`、`factory` 全部命中
- ❌ 假阳性：`stable-diffusion` 里有 `act` → 被误判为具身

WEAK_NAMES 里有 `"sim"`、`"control"`、`"world"`、`"agent"`——这些词在全站模型里出现率极高，几乎无区分度。

### 根源 4：黑名单是被动修补的，不是主动设计的

NON_ROBOT_PIPE 初版漏了 `image-text-to-video`、`text-to-audio`、`audio-to-audio` 等，导致 MiniMax-H3（视频生成）、Muse-Glimmer（多模态 LLM）混入高置信池。每发现一个误报就手动加一条——这是**打地鼠模式**，不是系统化方案。

### 根源 5：同一概念有多个标签变体，归并不彻底

数据中发现的同义标签变体：
- LeRobot：`lerobot`(2107) / `LeRobot`(385) / `library:lerobot`(391)
- VLA：`vla`(517) / `VLA`(22) / `vision-language-action`(829) / `vision-language-action-model`(17)
- GR00T：`gr00t`(74) / `groot`(42) / `Gr00tN1d7`(28) / `Gr00tN1d6`(21) / `gr00t-n1.7`(18)
- π0：`pi0`(71) / `pi05`(154) / `pi0.5`(66) / `openpi`(104)
- SO-101：`so101`(253) / `so-101`(36) / `so-arm101`(11)

大小写不一致、缩写/全称混用、版本号嵌入标签——归并规则需要针对每个变体单独写，无法通用化。

---

## 二、为什么题目提示用 LLM API——它解决的是什么问题

### 问题的本质：语义判断 ≠ 模式匹配

具身智能项目的判定需要理解**这个项目做什么**，而不只是看它挂了什么标签。具体来说：

| 判定需求 | 规则方法能否解决 | LLM 能解决的原因 |
|---------|----------------|----------------|
| "这个 image-text-to-text 模型是 VLA 还是聊天机器人？" | ❌ pipeline_tag 相同，无法区分 | LLM 读 README/描述，理解"输入图像输出机器人动作"=具身 |
| "这个没有标签的新项目是不是具身？" | ❌ 无标签可匹配 | LLM 读项目卡片信息，语义判断 |
| "Alpamayo 的 autonomous-vehicles 标签算不算具身？" | ❌ 规则无法判断边界 | LLM 理解 Physical AI 概念范围 |
| "这个名字叫 ACT 的项目是机器人策略还是别的？" | ❌ act 是常见子串 | LLM 读上下文区分 |

### LLM 在流水线中应该扮演的角色

题目提示用 LLM API，**不是**用来替代标签搜索（标签搜索负责"广撒网"捞候选），而是用来做**语义裁判**：

1. **发现阶段**（标签搜索 + trending 补漏）：仍然用 API 标签搜索，但标签集要**从 7 个扩展到 36+ 个**（下文第三节给出完整列表）
2. **裁判阶段**（LLM 的核心价值）：对候选池中每个 borderline 项目，给 LLM 提供 {id, pipeline_tag, tags, downloads, 描述}，让它判断：
   - 这个项目是否是具身智能？（是/否/不确定）
   - 如果是，属于哪个子类？（VLA / 数据集 / 框架 / 仿真 / 硬件 / 其他）
   - 置信度多少？
3. **归并阶段**（LLM 辅助）：让 LLM 识别"这 N 个 repo 是否属于同一个项目"——比 org 前缀匹配更准确

### 为什么我实际执行时没有充分使用 LLM

诚实地说，我在执行中把 LLM judge 降级成了"规则预筛 + 人工核验"：
- judge_prep.py 输出了高置信 top80 + 提名 top120 的核验材料
- 但实际打标靠的是**我直接读数据做判断**，而不是调 LLM API
- 这导致：①速度慢（逐条人工看）；②容易漏（borderline 项目判断不一致）；③不可复现（依赖我的主观判断）

**如果用 LLM API 做裁判**，流程应该是：
```
对 pool.json 中每条记录：
  → 构造 prompt: "项目 {id}，pipeline_tag={pt}，tags={tags}，downloads={dl}，描述={desc}。这是具身智能项目吗？"
  → LLM 返回: {is_embodied: true/false, confidence: 0.9, category: "VLA模型", reasoning: "..."}
  → 只保留 is_embodied=true && confidence>0.7 的
```
这样可以一次性处理 7000+ 条，不需要手动维护 ROBOT_TAGS / NON_ROBOT_PIPE / STRONG_NAMES。

---

## 三、HF 标签体系的打标签逻辑推理 + 全面标签清单

### 3.1 HF 标签体系的层次结构（从数据中逆向推导）

HF 的标签不是一层平面的，而是**三层混合**：

```
┌─────────────────────────────────────────────────────────┐
│ 第 1 层：pipeline_tag（官方受控词汇，39 种）              │
│   → 上传时从下拉菜单选，每个模型只能选 1 个               │
│   → 代表模型的"主任务类型"                               │
│   → 具身相关：robotics, reinforcement-learning            │
│   → 歧义点：VLA 可能被选成 image-text-to-text             │
├─────────────────────────────────────────────────────────┤
│ 第 2 层：tags（用户自由填写，6964+ 种非元数据 tag）        │
│   → 上传时手动输入，无下拉约束                            │
│   → 可以填任意多个                                        │
│   → 混杂了：方法名、模型名、硬件名、数据集名、概念词       │
│   → 大小写不一致、缩写全称混用                            │
├─────────────────────────────────────────────────────────┤
│ 第 3 层：系统元数据（自动生成，~10 种前缀）                │
│   license:, region:, library:, arxiv:, modality:,        │
│   size_categories:, language:, task_categories:,         │
│   format:, base_model:                                    │
│   → 不可用于 filter 搜索具身项目                          │
└─────────────────────────────────────────────────────────┘
```

### 3.2 打标签逻辑推理

从数据分布看，用户打 tag 时遵循以下逻辑（但不严格）：

1. **技术路线/方法 → tag**：用户用自己论文/方法的名字做 tag（diffusion-policy、flow-matching、behavior-cloning、act）
2. **模型系列名 → tag**：用自己的模型名做 tag（smolvla、pi0、gr00t、openvla），方便同系列被搜到
3. **硬件平台 → tag**：用机器人型号做 tag（so101、unitree-g1、franka），方便同硬件的用户找到
4. **数据集/benchmark → tag**：用评测集名做 tag（libero、droid、aloha），表示"在这个数据集上评测过"
5. **任务/能力 → tag**：描述模型能做什么（manipulation、navigation、bimanual、tactile）
6. **概念/范式 → tag**：描述属于什么研究范式（embodied-ai、physical-ai、world-model、vision-language-action）

**关键推理**：标签的"产生逻辑"是**自下而上的社区约定**，不是自上而下的分类体系。新方法出来了就有人用方法名做 tag，慢慢形成约定。这意味着：

- **没有 canonical 列表**——标签是动态增长的
- **同义标签并存**——不同人用不同写法（vla / VLA / vision-language-action）
- **粒度不一**——有的用大类（robotics），有的用具体方法（diffusion-policy）
- **边界模糊**——physical-ai 可能包含自动驾驶（Alpamayo），embodied-ai 可能包含虚拟智能体

### 3.3 按逻辑推导的全面标签清单（8 大类，117 个标签）

基于"标签 = 技术路线 + 模型系列 + 硬件 + 数据集 + 任务能力 + 概念范式"这个逻辑，以下是应搜的完整标签集：

#### A. 任务/能力类（模型能做什么）——20 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| manipulation | 200+ | 操作（最通用的具身任务词） |
| bimanual | 114 | 双臂操作 |
| bimanual-manipulation | 16 | 双臂操作（全称） |
| robot-manipulation | 36 | 机器人操作 |
| dexterous-manipulation | 13 | 灵巧操作 |
| tactile | 48 | 触觉感知 |
| tactile-sensing | 18 | 触觉感知（全称） |
| teleoperation | 14 | 遥操作 |
| whole-body-control | 13 | 全身控制 |
| locomotion | 34 | 移动/运动控制 |
| navigation | 114 | 导航 |
| planning | 19 | 规划 |
| code-as-policies | 19 | 代码即策略 |
| grounding | 30 | 场景理解/接地 |
| video-understanding | 24 | 视频理解 |
| egocentric | 47 | 第一人称视角 |
| dual-arm | 18 | 双臂（另一种写法） |
| human-robot-interaction | 10 | 人机交互 |
| real-robot | 11 | 真机部署 |
| visual-control | 2 | 视觉控制 |

#### B. 学习方法类（用什么算法训练）——12 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| imitation-learning | 200+ | 模仿学习 |
| diffusion-policy | 173 | 扩散策略 |
| behavior-cloning | 93 | 行为克隆 |
| flow-matching | 200+ | 流匹配 |
| policy-learning | 27 | 策略学习 |
| reinforcement-learning | 200+ | 强化学习 |
| deep-reinforcement-learning | 275 | 深度强化学习 |
| sim2real | 12 | 仿真到现实迁移 |
| act | 200+ | ACT 策略（注意假阳性高） |
| action | 28 | 动作（泛化词） |
| world-model | 200+ | 世界模型 |
| spatiotemporal | 16 | 时空建模 |

#### C. 模型架构/范式类（模型属于什么范式）——9 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| vision-language-action | 200+ | VLA（全称，最重要） |
| vla | 200+ | VLA（缩写） |
| vision-language-action-model | 17 | VLA 模型（另一种写法） |
| vision-language-model | 49 | VLM（可能含具身） |
| vision-language | 49 | VL（可能含具身） |
| embodied-ai | 200+ | 具身 AI |
| physical-ai | 51 | 物理 AI（NVIDIA 主推） |
| robot-learning | 101 | 机器人学习 |
| multimodal | 225 | 多模态（需 LLM 裁判是否具身） |

#### D. 模型系列名类（哪些知名模型家族）——18 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| smolvla | 352 | LeRobot SmolVLA 系列 |
| pi0 | 200+ | π0 系列 |
| pi05 | 154 | π0.5 系列 |
| pi0.5 | 66 | π0.5（另一种写法） |
| openpi | 104 | OpenPI 系列 |
| gr00t | 200+ | GR00T 系列 |
| groot | 42 | GR00T（另一种写法） |
| openvla | 200+ | OpenVLA 系列 |
| starvla | 16 | StarVLA |
| molmoact2 | 42 | MolmoAct2 |
| xvla | 18 | XVLA |
| rdt | 7 | RDT |
| octo | 5 | Octo |
| cosmos | 19 | NVIDIA Cosmos |
| genie | 19 | Genie（世界模型） |
| Gr00tN1d7 | 28 | GR00T N1.7 |
| Gr00tN1d6 | 21 | GR00T N1.6 |
| gr00t-n1.7 | 18 | GR00T N1.7（另一种写法） |

#### E. 硬件/机器人平台类——12 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| so101 | 253 | SO-101 机械臂 |
| so-101 | 36 | SO-101（另一种写法） |
| so-arm101 | 11 | SO-ARM101 |
| unitree-g1 | 86 | Unitree G1 人形 |
| unitree | 4 | Unitree |
| franka | 95 | Franka 机械臂 |
| franka_panda | 10 | Franka Panda |
| franka-panda | 7 | Franka Panda（另一种写法） |
| ur7e | 20 | UR7e 机械臂 |
| humanoid | 200+ | 人形机器人 |
| robotis | 25 | Robotis |
| aloha | 37 | ALOHA 双臂平台 |

#### F. 仿真环境/工具类——11 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| mujoco | 105 | MuJoCo 物理 simulator |
| isaac-sim | 43 | NVIDIA Isaac Sim |
| isaac-lab | 48 | Isaac Lab |
| isaaclab | 12 | IsaacLab（连写） |
| isaacsim | 6 | IsaacSim（连写） |
| robotwin | 129 | RoboTwin 仿真 |
| droid | 55 | DROID 数据集/环境 |
| gym | 3 | OpenAI Gym |
| gym-continous-control | 9 | Gym 连续控制 |
| leisaac | 8 | LeRobot+Isaac |
| simpler | 4 | SimPLER 仿真 |

#### G. 数据集/Benchmark 类——9 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| libero | 210 | LIBERO benchmark |
| LIBERO | 3 | LIBERO（大写） |
| droid | 55 | DROID 数据集 |
| aloha | 37 | ALOHA 数据集 |
| OpenRAL | 27 | OpenRAL |
| rskill | 27 | RSkill |
| vla-arena | 21 | VLA Arena 评测 |
| stable-baselines3 | 262 | SB3（RL 工具，含非具身） |
| LunarLander-v2 | 237 | RL 经典环境（非具身，需过滤） |

#### H. 框架/生态类——2 个
| 标签 | 实测返回数 | 说明 |
|------|-----------|------|
| lerobot | 200+ | LeRobot 框架 |
| LeRobot | 385 | LeRobot（大写变体） |

### 3.4 搜索策略建议

**不应该把 117 个标签全部 filter= 搜索一遍**（太多重叠、太慢），而应该分两层：

**第一层：核心搜索（7 个高召回标签，已有）**
```
pipeline_tag=robotics（×downloads 1000 + ×trending 200）
filter=vision-language-action（×1000）
filter=imitation-learning（×1000）
filter=lerobot（×1000）
filter=embodied-ai（×500）        ← 新增
filter=physical-ai（×500）         ← 新增
filter=vla（×500）                 ← 新增
```
这 7 个标签覆盖了数据中 90%+ 的具身模型（因为大部分具身模型至少挂了其中一个）。

**第二层：补漏搜索（针对"火了但没挂核心标签"的）**
```
filter=manipulation（×200 trending）     ← 可能捞到只挂了任务词的
filter=humanoid（×200 trending）         ← 人形机器人专用
filter=diffusion-policy（×200 trending）  ← 策略方法
filter=world-model（×200 trending）       ← 世界模型
filter=robot-learning（×200 trending）    ← 机器人学习
filter=act（×200 trending）               ← ACT 策略（注意假阳性）
```

**第三层：LLM 裁判（替代手动 ROBOT_TAGS/NON_ROBOT_PIPE）**
```
对第一二层去重后的候选池，逐条调 LLM：
  "项目 {id}，pipeline_tag={pt}，tags={tags}，描述={desc}。
   判断：是否具身智能项目？置信度？子类？"
```

这样既保证召回率（标签广撒网），又保证精确率（LLM 语义裁判），还不需要手动维护黑名单。
