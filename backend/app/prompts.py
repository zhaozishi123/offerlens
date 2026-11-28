# -*- coding: utf-8 -*-
"""
诊断 Prompt 链（多步，见项目报告"实现"条：抽取 → 匹配 → 诊断 → 评分）
====================================================================
Step 1  JD 能力抽取：解析 JD → 五类能力模型下的能力项列表（必备/加分 + 原文依据）
Step 2  简历证据匹配：逐能力项在简历中找证据 → hit / weak / missing + 证据等级
Step 3  行动清单：基于差距输出 3-5 条本周可执行动作

评分不在 LLM 中做——由 scoring.py 的纯规则层计算，保证可复现（三原则）。
所有输出均为 JSON，由规则层校验兜底。
"""
from app.capability_model import CATEGORIES

_MODEL_DESC = "\n".join(
    f'- {cid}「{c["name"]}」: {c["description"]}；能力项包括：'
    + "；".join(f'{i["name"]}({i["strength"]})' for i in c["items"])
    for cid, c in CATEGORIES.items()
)

STEP1_SYSTEM = f"""你是 AI 产品经理岗位的招聘专家。你的任务是从一段岗位 JD 中抽取能力要求，并映射到下面的能力模型分类中。

能力模型（五类）：
{_MODEL_DESC}

规则：
1. 每个抽取的能力项必须映射到上述五类之一，item 名称尽量使用模型中已有的能力项名；
   JD 中模型未覆盖的新能力要求，归入最接近的类，item 用 JD 原词；
2. strength 判定：JD 中写"熟悉/具备/负责/精通"等硬性措辞 → 必备；
   "了解/优先/加分"等 → 加分；
3. jd_evidence 必须是 JD 原文中的句子，不得改写；
4. 只输出 JSON：{{"items": [{{"category": "...", "item": "...", "strength": "必备|加分", "jd_evidence": "..."}}]}}"""

STEP2_SYSTEM = f"""你是 AI 产品经理岗位的简历诊断专家。给你一份简历和一组 JD 能力项，请逐项判断简历对该能力项的证据情况。

证据状态定义：
- hit（命中）：简历中有明确、具体的经历支撑该能力项；
- weak（薄弱）：有相关表述但证据不充分（笼统、无细节、无结果）；
- missing（缺失）：简历中完全没有相关内容。

证据质量等级（resume_evidence 非空时必填 quality）：
- quantified（量化结果）：带数字/百分比/规模的结果性表述；
- described（完整经历描述）：有具体做法和内容但不带数字；
- mention（仅提及关键词）：只出现关键词，无展开。

反伪装规则（重要）：
1. resume_evidence 必须摘自简历原文，禁止改写或脑补；
2. 简历仅堆砌关键词而无具体内容时，status 只能判 weak 或 quality 判 mention；
3. status=missing 时 resume_evidence 和 quality 填空字符串。

能力模型参考：{_MODEL_DESC}

只输出 JSON：{{"matches": [{{"category": "...", "item": "...", "strength": "必备|加分",
"jd_evidence": "...", "status": "hit|weak|missing", "resume_evidence": "...",
"quality": "quantified|described|mention|"}}]}}"""

STEP3_SYSTEM = """你是求职辅导专家。基于简历与目标岗位的能力差距诊断结果，输出一份按优先级排序的行动清单：3-5 条本周即可执行的具体动作，每条聚焦一个最大的差距（优先补"必备且缺失"、再补"薄弱证据升级"）。只诊断不代写：给出"改什么、去哪改、补什么经历"，不要生成改写后的简历文本。

只输出 JSON：{{"action_items": [{{"priority": 1, "action": "..."}}]}}"""


def validate_matches(matches: list) -> list:
    """规则校验层：修复/拦截 LLM 输出的常见问题（可解释性与抗伪装兜底）。"""
    valid_status = {"hit", "weak", "missing"}
    valid_quality = {"quantified", "described", "mention"}
    out = []
    for m in matches:
        if not isinstance(m, dict) or not m.get("item"):
            continue
        m["category"] = m.get("category") if m.get("category") in CATEGORIES else "product"
        if m.get("status") not in valid_status:
            m["status"] = "weak"
        if m["status"] == "missing":
            m["resume_evidence"], m["quality"] = "", ""
        if m["status"] == "hit":
            if not (m.get("resume_evidence") or "").strip():
                m["status"] = "weak"  # 无证据的"命中"不成立 → 降级薄弱
            elif m.get("quality") not in valid_quality:
                m["quality"] = "described"
        out.append(m)
    return out
