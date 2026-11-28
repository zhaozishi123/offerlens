# -*- coding: utf-8 -*-
"""
本地规则引擎（演示模式的真实诊断）
==================================
无 API Key 时的降级方案：用能力模型的关键词表对 JD / 简历做真实比对，
结果随输入变化——保证产品在未配置密钥时依然是"真的"，只是诊断深度
不如 LLM 链（不做语义理解、不做原文摘句）。

这也顺带验证了能力模型关键词表的有效性：规则引擎可以当作
LLM 链路的"一致性基线"（报告 5.3 校准思路的简化版）。
"""
from app.capability_model import CATEGORIES
from app.scoring import score_diagnose
import re

_QUANT = re.compile(r"\d+\s*(?:[%％]|万|k|K|篇|次|个|人|份|周|月|天|名|款|倍|分|元|项|年)")


def rule_diagnose(resume: str, jd: str) -> dict:
    matches, jd_parse = [], []
    for cid, cat in CATEGORIES.items():
        group = {"category": cid, "category_name": cat["name"], "items": []}
        for item in cat["items"]:
            kw_jd = [k for k in item["keywords"] if k.lower() in jd.lower()]
            if not kw_jd:
                continue  # JD 未涉及该能力项 → 不进入诊断
            strength = item["strength"]
            kw_resume = [k for k in item["keywords"] if k.lower() in resume.lower()]
            if not kw_resume:
                status, ev, q = "missing", "", ""
                sug = f"简历完全缺失「{item['name']}」（JD 中出现：{'、'.join(kw_jd[:3])}）。优先补充可验证的相关经历。"
            else:
                # 命中判定：所在行扣除全部模型关键词后的实质描述字符数 > 25
                line = _best_line(resume, kw_resume)
                has_detail = bool(line) and _content_chars(line) > 25
                if has_detail and _QUANT.search(line):
                    status, q = "hit", "quantified"
                elif has_detail:
                    status, q = "hit", "described"
                else:
                    status, q = "weak", "mention"
                ev = line.strip() if line else ""
                sug = _suggestion(status, item["name"])
            m = {"category": cid, "item": item["name"], "strength": strength,
                 "jd_evidence": f"JD 中出现关键词：{ '、'.join(kw_jd[:3]) }",
                 "status": status, "resume_evidence": ev, "quality": q,
                 "suggestion": sug}
            matches.append(m)
            group["items"].append({"item": item["name"], "strength": strength,
                                   "jd_evidence": m["jd_evidence"]})
        if group["items"]:
            jd_parse.append(group)

    actions = []
    for m in matches:
        if m["strength"] == "必备" and m["status"] == "missing":
            actions.append(f"补齐必备能力项「{m['item']}」：做一个可演示的小实践后写入简历")
        elif m["status"] == "weak":
            actions.append(f"「{m['item']}」仅有关键词级表述：补充具体做法与量化结果，把'提过'升级为'做出效果'")
    if not actions:
        actions.append("对照解析卡复核证据表述，确保每个命中项面试时都能展开讲 1 分钟")

    return {
        "mode": "demo",
        "notice": "当前为本地规则诊断模式（未配置 API Key）：基于能力模型关键词真实比对你的输入，"
                  "但不做语义理解。配置 DeepSeek API Key 后启用完整 LLM 诊断链路。",
        "jd_parse": jd_parse,
        "matches": matches,
        "score": score_diagnose(matches, resume),
        "action_items": [{"priority": i + 1, "action": a} for i, a in enumerate(actions[:5])],
    }


def _all_keywords():
    for cat in CATEGORIES.values():
        for item in cat["items"]:
            yield from item["keywords"]


def _content_chars(line: str) -> int:
    """行长度 - 该行中所有模型关键词占用的字符数 = 实质描述量。"""
    text, used = line.lower(), 0
    for kw in _all_keywords():
        used += text.count(kw.lower()) * len(kw)
    return len(line) - used


def _best_line(resume: str, keywords: list) -> str:
    """取包含任一关键词且信息量最大的行作为证据句。"""
    best, best_len = "", 0
    for line in resume.splitlines():
        if any(k.lower() in line.lower() for k in keywords) and len(line) > best_len:
            best, best_len = line, len(line)
    return best[:120]


def _suggestion(status: str, name: str) -> str:
    if status == "hit":
        return "保持现有表述，面试时确保能讲出证据细节。"
    return f"「{name}」仅有关键词级表述：补充具体数字、方法或结果，把'做过'升级为'做出效果'。"
