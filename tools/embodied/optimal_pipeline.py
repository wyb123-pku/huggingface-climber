# -*- coding: utf-8 -*-
"""
==============================================================================
HuggingFace 具身智能 Top10 —— 最优流水线（详细注释版）
==============================================================================
【这个程序做什么】
  从 HuggingFace 抓取"具身智能"相关项目（模型/数据集/Space），
  经过 5 层漏斗（抓取→去重→竞争力过滤→语义过滤→项目归并），
  最后按 4 个热度指标加权打分，输出当下最火的 Top10 榜单。

【整体流程（对应 main() 里的 [1]~[11] 步）】
   抓取/加载 → 去重 → 竞争力过滤 → 语义过滤 → 快照数据覆盖
   → 按项目归并 → 打分排序 → 打印 → 存 JSON → 与旧榜对比

【本版策略的来源（三轮实验的结论）】
  1. 用 24 个"精确率经过实测"的标签去搜，不再用全站总榜
     （总榜前 1000 里一个具身项目都没有，白抓）
  2. 不设 "trending 安全网"
     （实验证明：光有 trending 没有领域标签的项目 100% 是 LLM/图像模型误入）
  3. LLM 不参与在线判断
     （语义判断力全部"编译"成下面的标签表 + 黑名单，本地规则即可复现）
  4. GitHub topic 搜索彻底废弃
     （354 条结果里 352 条与 HF 无对应，贡献为 0；GitHub 只作交付链接，★不参与评分）
==============================================================================
"""
import json, urllib.request, urllib.parse, sqlite3, time, math, os
from collections import defaultdict

# ==================== 路径配置 ====================
# ROOT = 仓库根目录。本脚本位于 tools/embodied/，向上三级。
# 候选池在 data/，展示成品写 outputs/embodied/，快照库是 data/snapshot.db
# （gitignore，由 daily_snapshot.py 生成）。
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")                        # 候选池数据目录（pool.json 在里面）
OUTPUT = os.path.join(ROOT, "outputs", "embodied")       # 结果输出目录（optimal_top10.json）
DB = os.path.join(ROOT, "data", "snapshot.db")           # 每日热度快照数据库（更权威的数据源）
HF = "https://huggingface.co/api"       # HuggingFace 官方 API 根地址
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}  # 伪装浏览器 UA，防被拒

# ==================== 标签分层（候选池的"捕鱼网"） ====================
# T1 = 高精确率标签（实测命中即 ≥80% 是具身项目），搜到就直接要。
#      覆盖：领域总称(robotics/embodied-ai)、技术路线(imitation-learning/
#      vision-language-action/diffusion-policy)、知名系列(pi0/gr00t/openvla)。
T1 = ["robotics","embodied-ai","physical-ai","robot-manipulation","lerobot",
      "imitation-learning","vision-language-action","vla","pi0","gr00t",
      "openvla","smolvla","diffusion-policy","behavior-cloning","humanoid",
      "teleoperation","dexterous"]
# T2 = 中精确率标签（40-80% 是具身），搜到后还要再过一遍黑名单检查
#      （比如 manipulation 可能命中"图像处理"类非具身项目）。
T2 = ["manipulation","robot-learning","locomotion","sim2real","bimanual","tactile","policy-learning"]
# 弃用的低精确率标签（<30%，误伤太多）：
#   flow-matching(命中TTS/音乐) / world-model(命中LLM网页agent) /
#   act(子串假阳性多) / navigation(命中车载导航等)

# ==================== 非具身 pipeline_tag 黑名单 ====================
# pipeline_tag 是 HF 官方给模型分的"任务类型"。
# 一个条目如果被归到下面这些任务，几乎不可能是具身智能项目。
# 【历史教训】第一版漏了 image-text-to-text / conversational / any-to-any，
# 导致 LLM/VLM 项目洪水涌入，Top10 全是 Qwen/unsloth——这个黑名单是
# 整个项目里最关键的一段配置。
NON_EMB_PIPE = {
    "text-generation","text2text-generation","text-to-image","text-to-video",
    "text-to-speech","automatic-speech-recognition","speech-to-text","audio-to-audio",
    "image-classification","object-detection","image-segmentation","fill-mask",
    "feature-extraction","sentence-similarity","zero-shot-classification",
    "question-answering","token-classification","translation","summarization",
    "table-question-answering","text-classification","mask-generation",
    "depth-estimation","video-classification","unconditional-image-generation",
    "image-to-image","image-to-text","other","image-text-to-text","conversational",
    "any-to-any","video-to-text","text-to-3d","tabular-classification",
    "tabular-regression","time-series-forecasting","graph-ml","protein-folding",
}

# ==================== 归并表：HF 组织名 → 项目名 ====================
# 为什么要归并？同一个项目在 HF 上往往散落多个 org/多个 repo
# （比如 OpenVLA 的微调版分散在 5 个 org 下；LeRobot 全家桶 62 个 repo）。
# 不归并的话 Top10 会被一家刷屏。
# 键 = HF 的 org 前缀（id 里 "/" 前面的部分），值 = 收拢后的项目名。
MERGE = {
    "physical-intelligence": "π0",
    # OpenVLA 官方 + 各路社区微调版，全收拢为同一个项目
    "openvla": "OpenVLA", "Sakits": "OpenVLA", "moojink": "OpenVLA",
    "xlang-org": "OpenVLA", "UCSC-VLAA": "OpenVLA",
    "BAAI": "RoboBrain", "FlagOpen": "RoboBrain",
    "robotics-diffusion-transformer": "RDT-1B",
    "notmahi": "Dobb-E", "rail-berkeley": "Octo", "octo-models": "Octo",
    "unitreerobotics": "UnifoLM-VLA",
    "XiaomiRobotics": "Xiaomi Robotics-1", "tencent": "Hy-Embodied",
    "x-humanoid-robomind": "RoboMIND", "agibot-world": "AgiBot World",
    "OpenGalaxea": "Galaxea", "griffinlabs": "Galaxea",
    "InternRobotics": "InternVLA", "OpenMOSS-Team": "OmniAction",
    "NeoteAIEmbodied": "OpenNeoData", "NeoteAI": "OpenNeoData",
    "ACERobotics": "ACE-Data", "simple-world-lab": "HiFi-UMI-2K",
    "XDOF": "ABC-130k", "builddotai": "Egocentric-100K",
    "ropedia-ai": "xperience-10m", "RealSourceData": "RealSource-World",
    "UMTRI": "MatPredict", "UMass-Embodied-AGI": "TesserAct",
    "Cognition2ActionLab": "HEX", "OpenHLM": "OpenHLM",
    "SingularityEdge": "FlyDrone-ESN", "INTACT-JEPA": "INTACT",
    "FastFlowLM": "FastFlowLM", "hustvl": "HustVL", "Liyux": "FMLP-Policy",
    "MoAIBo": "MoAIBo", "Vertax": "Vertax", "XXXXyu": "Cosmos3-Edge-Policy",
    "haohw": "Cosmos3-Tactile", "mad-bot": "Cortex", "ngocthuong2212": "ICRA2026-MIX36",
    "yuuu94": "W2-VLA", "H-EmbodVis": "TurboVLA", "axisrobotics": "Franka-Dataset",
    "BitRobot": "HIW-500", "behavior-1k": "BEHAVIOR-1K",
    "leggedrobotics": "GrandTour", "ssr-xembodiment": "X-RobotWin",
    "periphanes": "Droid-Filtered", "ViaCatalyst": "ViaCatalyst",
    "jiamig": "taf-dataset", "Lijiaxin0111": "MVOIK-4D",
    "hzxie": "DOM", "MINT-SJTU": "LA-33K",
    "UCLA-VAIL": "UrbanVerse", "theairlabcmu": "TartanGround",
    "xlangai": "BRIGHT",
}

def project_of(e):
    """判断一条 HF 条目属于哪个"项目"。
    优先级：特殊分支（按 org 逐个精细处理）> 查 MERGE 表 > 用 org 本身当项目名。
    下面 5 个特殊分支全是踩坑后补的修复。"""
    # org = id 里 "/" 前面的部分，如 "nvidia/GR00T-N1" → "nvidia"
    org = e["id"].split("/")[0] if "/" in e["id"] else e["id"]
    low = e["id"].lower()  # 整条 id 转小写，便于子串匹配

    # ---- 分支1：nvidia 旗下有 4 个独立项目，不能混为一谈 ----
    if org == "nvidia":
        if "alpamayo" in low: return "Alpamayo"        # 2026 新旗舰
        if "groot" in low or "gr00t" in low: return "GR00T-N1"  # 人形基座系列
        if "physicalai" in low or "physical-ai" in low: return "GR00T-N1"  # 配套数据集
        if "cosmos" in low: return "Cosmos"            # 世界模型
        if "gear" in low: return "GEAR-SONIC"          # 生成式环境
        return "GR00T-N1"  # 兜底假设：nvidia 未识别的具身杂项归 GR00T
                           # （若 NVIDIA 发全新系列会失效，已知的时间边界）
    # ---- 分支2：microsoft 旗下 magma/musevla/molmo 是三个不同项目 ----
    if org == "microsoft":
        if "magma" in low: return "Magma-8B"
        if "musevla" in low or "villa" in low: return "MuseVLA"
        if "molmo" in low or "act2" in low: return "MolmoAct2"
        return "microsoft-other"  # 非具身的微软模型，不参与排名
    # ---- 分支3：allenai 的动作模型（molmo 系列）单独算 ----
    if org == "allenai":
        if "molmo" in low: return "MolmoAct2"
        return "AllenAI-other"
    # ---- 分支4：lerobot 命名空间拆分（重要修复）----
    # π0 的权重虽然挂在 lerobot/ 下（lerobot/pi0_base 等），但它属于
    # Physical Intelligence 的 π0 项目。不拆的话 π0 的下载量全记在 LeRobot 头上。
    if org == "lerobot":
        if "pi0" in low or "pi05" in low or "pi0fast" in low:
            return "π0"
        return "LeRobot"
    if org in ("HuggingFaceVLA", "HuggingFaceRobotics"):
        if "pi0" in low or "pi05" in low:
            return "π0"
        return "LeRobot"
    # ---- 分支5：openbmb 细分（重要修复）----
    # 面壁的 MiniCPM5/VoxCPM/TTS 等 LLM、语音模型不含 robot/manip 字样，
    # 直接归并会让"MiniCPM-RobotManip"虚增 366 万假下载。只收真正含
    # robot/manip/track 的具身模型，其余丢弃。
    if org == "openbmb":
        if any(k in low for k in ["robot", "manip", "track"]):
            return "MiniCPM-RobotManip"
        return "openbmb-other"  # 非具身 MiniCPM 系，不参与排名
    # ---- 兜底：查归并表；查不到就用 org 名本身当项目名 ----
    return MERGE.get(org, org)

# ==================== 知名项目元信息（仅用于展示，不影响排名） ====================
# 作用：项目上榜后，给它配上人工核验过的分类/链接/一句话描述。
# 注意：这里没有 score/rank/downloads —— 排名完全由数据算出，
# 这个表只决定"上榜后长什么样"，不决定"谁上榜"。
KNOWN_INFO = {
    "LeRobot": {"cat":"框架·策略模型·数据集","hf":"https://huggingface.co/lerobot/smolvla_base","gh":"https://github.com/huggingface/lerobot","desc":"HuggingFace 官方开源机器人学习框架，托管 SmolVLA/π0/pi0.5 等权重全家桶（62 repo），领域内下载量与关注度双第一。"},
    "GR00T-N1": {"cat":"人形基座模型·数据","hf":"https://huggingface.co/nvidia/GR00T-N1.7-3B","gh":"https://github.com/NVIDIA/Isaac-GR00T","desc":"NVIDIA 人形机器人通用基座模型（N1/N1.5/N1.6/N1.7 系列），配套仿真数据累计 172 万下载。"},
    "OpenVLA": {"cat":"开源 VLA 模型","hf":"https://huggingface.co/openvla/openvla-7b","gh":"https://github.com/openvla/openvla","desc":"最主流开源视觉-语言-动作模型，7B 参数，社区微调版本众多。"},
    "π0": {"cat":"通用机器人策略模型","hf":"https://huggingface.co/physical-intelligence/fast","gh":"https://github.com/allenzren/open-pi-zero","desc":"Physical Intelligence 通用机器人策略模型，权重经官方与 LeRobot 渠道分发。"},
    "Alpamayo": {"cat":"Physical AI 新旗舰","hf":"https://huggingface.co/nvidia/Alpamayo2-Super","gh":"https://github.com/NVIDIA/Isaac-GR00T","desc":"NVIDIA 2026 年 Physical AI 新旗舰，今日领域内 trending 第 1。"},
    "MolmoAct2": {"cat":"动作-世界统一模型","hf":"https://huggingface.co/allenai/MolmoAct2","gh":"https://github.com/allenai/MolmoAct","desc":"AI2 基于 Molmo 打造的动作模型，统一理解、生成与动作。"},
    "Magma-8B": {"cat":"多模态具身基础模型","hf":"https://huggingface.co/microsoft/Magma-8B","gh":"https://github.com/microsoft/Magma","desc":"微软 CVPR 2025 多模态 AI 基础模型，覆盖 UI 导航与机器人操作。"},
    "ABC-130k": {"cat":"操作数据集","hf":"https://huggingface.co/datasets/XDOF/ABC-130k","gh":"","desc":"2026-06 发布的 13 万条真实遥操作数据，两个月下载量逼近 59 万。"},
    "xperience-10m": {"cat":"具身体验数据集","hf":"https://huggingface.co/datasets/ropedia-ai/xperience-10m","gh":"","desc":"1000 万帧第一人称具身体验数据，10 万下载 + 今日 trending 6。"},
    "AgiBot World": {"cat":"开源具身数据集","hf":"https://huggingface.co/datasets/agibot-world/AgiBotWorld2026","gh":"","desc":"智元机器人开源真机遥操作数据集，中国具身智能开源代表作。"},
    "RDT-1B": {"cat":"扩散策略模型","hf":"https://huggingface.co/robotics-diffusion-transformer/rdt-1b","gh":"https://github.com/thu-ml/RoboticsDiffusionTransformer","desc":"清华扩散策略模型，1B 参数。"},
    "Octo": {"cat":"通用机器人策略","hf":"https://huggingface.co/rail-berkeley/octo","gh":"https://github.com/rail-berkeley/octo","desc":"Berkeley 通用机器人策略模型。"},
    "RoboBrain": {"cat":"机器人操作模型","hf":"https://huggingface.co/BAAI/RoboBrain2.0-7B","gh":"https://github.com/FlagOpen/RoboBrain","desc":"智源机器人操作模型。"},
    "OmniAction": {"cat":"全模态操作数据集","hf":"https://huggingface.co/datasets/OpenMOSS-Team/OmniAction","gh":"","desc":"OpenMOSS 全模态操作数据集+模型。"},
    "InternVLA": {"cat":"统一理解生成动作","hf":"https://huggingface.co/InternRobotics","gh":"https://github.com/InternRobotics/InternVLA-A-series","desc":"上海AI实验室统一理解生成动作模型。"},
    "MiniCPM-RobotManip": {"cat":"机器人操作模型","hf":"https://huggingface.co/openbmb/MiniCPM-RobotManip","gh":"https://github.com/OpenBMB/MiniCPM-o","desc":"面壁智能机器人操作模型。"},
    "Egocentric-100K": {"cat":"第一人称具身视频","hf":"https://huggingface.co/datasets/builddotai/Egocentric-100K","gh":"","desc":"BuildDotAI 第一人称具身视频数据集。"},
    "HiFi-UMI-2K": {"cat":"UMI 高频操作数据","hf":"https://huggingface.co/datasets/simple-world-lab/HiFi-UMI-2K","gh":"","desc":"UMI 高频灵巧操作数据。"},
}

# ==================== 网络抓取 ====================
def hf_get(path, params):
    """带重试的 HF API GET 请求。
    失败重试 2 次（间隔 2 秒），3 次都失败就返回空列表（跳过该路）。"""
    qs = urllib.parse.urlencode(params)
    url = f"{HF}/{path}?{qs}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception as e:
            if attempt < 2: time.sleep(2)
            else: return []

def fetch_new_tags():
    """增量抓取：用 24 个标签重新搜一遍 HF，只保留 pool 里没有的新条目。
    返回两样东西：已有池 / 新抓的条目。
    细节：
      - models 板块跑全部 24 个标签（每个按下载量取前 200）
      - datasets / spaces 板块只跑高精确率标签子集（这两板块噪声大，
        且实测 datasets/spaces 用 pipeline_tag 参数不生效，必须用 filter=）
      - 每次请求间隔 0.15 秒，礼貌限速防封
    """
    existing = json.load(open(os.path.join(DATA, "pool.json"), encoding="utf-8"))
    # 已见过的 HF 条目 id 集合（github 类型除外，它不参与去重）
    existing_ids = set(e["id"] for e in existing if e.get("type") != "github")
    new = []
    # --- models：全部 24 个标签 ---
    for tag in T1 + T2:
        for m in hf_get("models", {"filter":tag,"sort":"downloads","direction":"-1","limit":200}):
            if m["id"] not in existing_ids:
                m["type"]="model"; new.append(m)
        time.sleep(0.15)
    # --- datasets：只跑 5 个最高精确率标签 ---
    for tag in ["robotics","embodied-ai","physical-ai","lerobot","robot-manipulation"]:
        for m in hf_get("datasets", {"filter":tag,"sort":"downloads","direction":"-1","limit":200}):
            if m["id"] not in existing_ids:
                m["type"]="dataset"; new.append(m)
        time.sleep(0.15)
    # --- spaces：只跑 4 个最高精确率标签 ---
    for tag in ["robotics","embodied-ai","physical-ai","lerobot"]:
        for m in hf_get("spaces", {"filter":tag,"sort":"downloads","direction":"-1","limit":100}):
            if m["id"] not in existing_ids:
                m["type"]="space"; new.append(m)
        time.sleep(0.15)
    return existing, new

# ==================== 过滤规则 ====================
def norm(e):
    """把 API 原始返回统一成精简结构（只留后面要用的 7 个字段，
    统一小写、把 None 兜底成 0，避免后面处理时报错）。"""
    return {
        "id": e.get("id",""),
        "type": e.get("type","model"),
        "pipeline_tag": e.get("pipeline_tag","") or "",
        "tags": [t.lower() for t in (e.get("tags") or [])],
        "downloads": e.get("downloads",0) or 0,
        "likes": e.get("likes",0) or 0,
        "trendingScore": e.get("trendingScore",0) or 0,
    }

def is_competitive(e):
    """竞争力过滤（第一道漏斗，粗筛）：
    下载量≥200 或 trending≥1 或 likes≥5，三者满足其一即可。
    依据覆盖分析实测：三项全无的条目 1796 条里 100% 是假阳性
    （挂错标签的无关项目），先扔掉不心疼，能砍掉一半以上处理量。"""
    return e["downloads"] >= 200 or e["trendingScore"] >= 1 or e["likes"] >= 5

def is_embodied(e):
    """语义过滤（第二道漏斗，核心算法）：
    判断"这条目是不是具身智能项目"。判定顺序 = 证据强度从高到低，
    命中任何一层就立即返回。"""
    pt = e.get("pipeline_tag","")          # HF 官方任务类型
    tags = set(e.get("tags") or [])        # 社区标签集合
    name = e.get("id","").lower()          # 条目全名（含 org 前缀）

    # 层1：官方管线直接标了 robotics —— 最强证据，直接放行
    if pt == "robotics": return True
    # 层2：概念标签命中（领域总称/技术路线）—— 次强证据
    conceptual = {"robotics","embodied-ai","physical-ai","robot-manipulation","lerobot",
        "imitation-learning","vision-language-action","vla","diffusion-policy",
        "behavior-cloning","humanoid","teleoperation","dexterous"}
    if tags & conceptual: return True
    # 层3：知名系列标签命中（具体到型号的标签不可能误挂）
    series = {"pi0","gr00t","openvla","smolvla"}
    if tags & series: return True
    # 层4：T2 中精确率标签命中 —— 还要过黑名单
    #      （比如挂了 manipulation 但管线是 text-generation 的是 LLM，拒）
    if tags & set(T2):
        if pt in NON_EMB_PIPE: return False
        return True
    # 层5：项目名里含极特定词（org 名/项目名，误伤率≈0），无视管线直接放行。
    #      【这行救回了 Magma-8B】——它的管线是 image-text-to-text（在黑名单），
    #      但名字里的 magma 足以证明身份。
    very_specific = ["physical-intelligence", "lerobot", "gr00t", "groot", "openvla",
                     "alpamayo", "molmoact", "magma", "agibot", "xperience",
                     "openpi", "smolvla", "robobrain", "musevla", "minicpm-robot",
                     "internrobotics", "unitreerobotics", "xiaomirobotics"]
    if any(k in name for k in very_specific):
        return True
    # 层6：项目名含通用词（robot/embod/vla...）—— 词太泛，必须管线不在黑名单
    #      （比如 "my-robot-story-generator" 挂 text-generation 的要拒）
    generic = ["robot", "embod", "vla", "pi0", "manip", "humanoid"]
    if any(k in name for k in generic) and pt not in NON_EMB_PIPE: return True
    # 层7：不设 trending 安全网！
    #      第一版曾有"trending≥5 就放行"的兜底规则，结果 LLM/VLM 洪水全从
    #      这进来（全站 trending 榜上具身项目根本排不进前 200）。
    #      结论：trending 只用于排名打分，不能用于判断"是不是具身"。
    return False

# ==================== 主流程 ====================
def main():
    print("=" * 70)
    print("Optimized Pipeline for HF Embodied AI Top 10")
    print("=" * 70)

    # ---- [1] 加载已有池 + 增量抓新标签 ----
    print("\n[1] Loading existing pool + fetching new tags...")
    existing, new_items = fetch_new_tags()
    print(f"  Existing pool: {len(existing)} items")
    print(f"  New items from extended tags: {len(new_items)}")

    # ---- [2] 合并 + 去重 ----
    # 已有池里的 GitHub 条目不参与（只是历史存档，不是 HF 候选）；
    # 新旧条目统一 norm() 后按 (type, id) 去重。
    all_items = []
    for e in existing:
        if e.get("type") != "github":
            all_items.append(norm(e))
    for e in new_items:
        all_items.append(norm(e))
    seen = set()
    deduped = []
    for e in all_items:
        k = (e["type"], e["id"])
        if k not in seen:
            seen.add(k)
            deduped.append(e)
    print(f"  Total unique items: {len(deduped)}")

    # ---- [3] 竞争力过滤（三有一票）----
    comp = [e for e in deduped if is_competitive(e)]
    print(f"\n[2] Competitiveness filter: {len(deduped)} -> {len(comp)}")

    # ---- [4] 语义过滤（是不是具身）----
    emb = [e for e in comp if is_embodied(e)]
    print(f"[3] Semantic filter (embodied): {len(comp)} -> {len(emb)}")

    # ---- [5] 用 snapshot.db 的最新快照覆盖热度数据 ----
    # 为什么要覆盖：pool.json 里的下载量是"抓取那一刻"的旧值；
    # snapshot.db 是每日 03:00 自动抓的快照，更权威、更"今日"。
    # 覆盖后 trending 才反映最新一天的真实热度。
    if os.path.exists(DB):
        try:
            conn = sqlite3.connect(DB, timeout=5)
            # 取库里最新一天的日期
            row = conn.execute("SELECT MAX(date) FROM snapshot").fetchone()
            if row and row[0]:
                snap = {}
                # 把该日全部条目读成 {(类型, id): (下载,点赞,trending)} 字典
                for r in conn.execute("SELECT item_type,id,downloads,likes,trending FROM snapshot WHERE date=?", (row[0],)):
                    snap[(r[0], r[1])] = (r[2], r[3], r[4])
                updated = 0
                for e in emb:
                    key = (e["type"], e["id"])
                    if key in snap:
                        e["downloads"], e["likes"], e["trendingScore"] = snap[key]
                        updated += 1
                print(f"[4] Fresh trending from snapshot.db ({row[0]}): {updated} items updated")
            conn.close()
        except Exception as ex:
            # 快照库不可用也不致命，继续用 pool 里的旧数据
            print(f"[4] snapshot.db unavailable: {str(ex)[:50]}")

    # ---- [6] 按项目归并（条目级 → 项目级）----
    # 同一项目的所有 repo 收拢成一条记录：
    #   downloads / likes 求和（一个项目所有仓库累加）
    #   trendingScore 取最大值不求和（防止 62 个 repo 的 LeRobot 在
    #     trending 维度靠"人海战术"碾压所有对手）
    #   tags 过滤掉 license:/region:/library: 等 HF 元数据标签，只留语义标签
    projects = {}
    for e in emb:
        pname = project_of(e)
        p = projects.setdefault(pname, {
            "name": pname, "types": set(), "items": [],
            "downloads": 0, "likes": 0, "trendingScore": 0,
            "tags": set(), "pipeline_tags": set(),
        })
        p["types"].add(e["type"])
        p["downloads"] += e["downloads"]
        p["likes"] += e["likes"]
        p["trendingScore"] = max(p["trendingScore"], e["trendingScore"])
        p["tags"].update(t for t in e["tags"] if not any(t.startswith(p2) for p2 in ["license:","region:","library:","arxiv:","modality:","size_","language:","task_categories:","format:","base_model:","dataset:"]))
        p["pipeline_tags"].add(e["pipeline_tag"])
        p["items"].append(e["id"])
    print(f"\n[5] Merged to {len(projects)} projects")
    # 项目成员数（展示用）
    for p in projects.values():
        p["n_items"] = len(p["items"])

    # ---- [7] 打分（本流水线的"裁判公式"）----
    # 方法：min-max 归一化 —— 每个指标除以全场最大值，压到 0~1，再加权求和×100。
    #   * downloads / likes 取 log 再归一：它们是长尾分布，log 压缩后差距才不失真
    #   * trendingScore 用【原始值】不取 log：它本身是 0~21 的组合指标，
    #     取 log 会把 trend=5 放大到接近满分的 60%
    #     （bones-studio 误进 Top10 那次就是这么来的）
    #   * 权重体现任务口径"当下最火"：trending 0.45 最高，
    #     downloads 0.30 次之，likes 0.25（纯 HF 口径，无 GitHub★）
    all_dl = [math.log(p["downloads"]+1) for p in projects.values()]
    all_lk = [math.log(p["likes"]+1) for p in projects.values()]
    max_dl = max(all_dl) if all_dl else 1
    max_lk = max(all_lk) if all_lk else 1
    max_tr = max(p["trendingScore"] for p in projects.values()) or 1  # 原始最大值
    W_DL, W_LK, W_TR = 0.30, 0.25, 0.45   # 纯 HF 口径：trending > downloads > likes
    for p in projects.values():
        s = (W_DL * math.log(p["downloads"]+1) / max_dl +
             W_LK * math.log(p["likes"]+1) / max_lk +
             W_TR * p["trendingScore"] / max_tr)
        p["score"] = round(s * 100, 1)

    # 按分数从高到低排序 —— 全程序的排名唯一出处，无任何硬编码名单
    ranked = sorted(projects.values(), key=lambda p: -p["score"])

    # ---- [8] 打印 Top 25 榜单 ----
    print("\n" + "=" * 100)
    print(f"{'#':>2} {'score':>6} {'dl':>12} {'likes':>6} {'trend':>5} {'n':>4}  name")
    print("-" * 100)
    for i, p in enumerate(ranked[:25], 1):
        print(f"{i:2d} {p['score']:6.1f} {p['downloads']:>12,} {p['likes']:>6} {p['trendingScore']:>5} {p['n_items']:>4}  {p['name']}")
    print("=" * 100)

    # ---- [9] 构建输出 JSON ----
    def build_entry(p, rank):
        """把一个项目打包成输出 JSON 的一条记录。
        KNOWN_INFO 里有人工信息就用（链接/描述更准），
        没有就用默认值（HF 链接用第一个成员 repo 拼，分类用板块类型拼）。"""
        info = KNOWN_INFO.get(p["name"], {})
        main_item = p["items"][0] if p["items"] else ""
        hf_url = info.get("hf", f"https://huggingface.co/{main_item}")
        gh_url = info.get("gh", "")
        return {
            "rank": rank,
            "name": p["name"],
            "category": info.get("cat", "+".join(sorted(p["types"]))),
            "hf_url": hf_url,
            "github_url": gh_url,
            "downloads": p["downloads"],
            "likes": p["likes"],
            "trending": p["trendingScore"],
            "score": p["score"],
            "item_count": p["n_items"],
            "item_ids": p["items"][:8],     # 只展示前 8 个成员（截断，非丢弃）
            "tags": sorted(p["tags"])[:8],  # 同上
            "desc": info.get("desc", ""),
        }

    top10 = [build_entry(p, i+1) for i, p in enumerate(ranked[:10])]  # 前 10 名
    alts = [build_entry(p, i+11) for i, p in enumerate(ranked[10:16])]  # 备选 6 名

    output = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "strategy": "HF-only: 24 tags(3 tiers) + competitiveness filter + semantic filter + org merge + min-max score(tr=0.45,dl=0.30,lk=0.25, no github stars)",
        "pool_stats": {   # 漏斗各层条目数，方便核对过滤比例
            "total_unique": len(deduped),
            "after_competitive": len(comp),
            "after_semantic": len(emb),
            "projects": len(projects),
        },
        "top10": top10,
        "alternates": alts,
    }

    out_path = os.path.join(OUTPUT, "optimal_top10.json")
    os.makedirs(OUTPUT, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\nSaved to {out_path}")

    # ---- [10] 与最初人工定稿版对比（仅打印，不回流不影响排名）----
    # 注意：这里读的 top10.json 是 8-14 的人工定稿版，只用来打印
    # "(was: xxx) -> CHANGED" 的对照信息，绝不参与任何计算。
    orig_path = os.path.join(ROOT, "archive", "data", "top10.json")  # 08-14 人工定稿（可选归档，不存在则跳过对比）
    if os.path.exists(orig_path):
        orig = json.load(open(orig_path, encoding="utf-8"))
        orig_names = [p["name"].split(" (")[0] for p in orig["top10"]]
        new_names = [p["name"] for p in top10]
        print("\n=== Comparison with original Top 10 ===")
        for i in range(10):
            o = orig_names[i] if i < len(orig_names) else "?"
            n = new_names[i] if i < len(new_names) else "?"
            mark = "= same" if o == n else "-> CHANGED"
            print(f"  #{i+1}: {n:25s} (was: {o}) {mark}")
        new_only = [n for n in new_names if n not in orig_names]
        dropped = [o for o in orig_names if o not in new_names]
        if new_only: print(f"  New entries: {new_only}")
        if dropped: print(f"  Dropped: {dropped}")

if __name__ == "__main__":
    main()
