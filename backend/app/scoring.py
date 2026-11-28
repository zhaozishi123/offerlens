# -*- coding: utf-8 -*-
"""
规则评分层（纯 Python，不用 LLM）
=================================
对应项目报告第五节评分规则设计：

设计三原则：
- 可解释：每一分都能指出依据（命中哪条 JD 原文、简历哪句话）；
- 可复现：评分计算全部为确定性规则，同一输入结果恒定；
  （LLM 抽取/匹配环节用低温度 + JSON 约束控制波动，分差目标 ≤3）
- 抗伪装：关键词堆砌不加分——hit 必须锚定简历原文，
  quality=mention（仅关键词）在证据质量维度大幅扣分。

分值结构（总分 100）：
  能力项匹配 60：五类按 JD 频次赋权（ai_practice 20 / product 15 /
                ai_tech 10 / user_data 10 / soft_ethics 5），类内按命中比例给分
  证据质量   20：quantified=1.0 / described=0.7 / mention=0.3，按命中项数取均值
  经历量化   10：简历中带数字的成果占比（正则统计）
  岗位定制度 10：简历与 JD 方向的贴合度（由匹配结果的类别覆盖度近似）
"""
import re

from app.capability_model import CATEGORIES, EVIDENCE_LEVELS, SCORE_STRUCT, grade_of

# 简历中"量化成果"识别：数字 + 常见成果单位/指标词
_QUANT_PATTERNS = re.compile(
    r"\d+\s*(?:[%％]|万|k|K|篇|次|个|人|份|周|月|天|名|款|倍|分|元)"
)


def score_diagnose(matches: list, resume: str) -> dict:
    match_score, cat_detail = _match_score(matches)
    evidence_score = _evidence_score(matches)
    quant_score, quant_ratio = _quantified_score(resume)
    fit_score = _fit_score(matches)
    total = round(match_score + evidence_score + quant_score + fit_score, 1)

    return {
        "total": total,
        "grade": grade_of(total),
        "breakdown": {
            "match": {"score": match_score, "max": SCORE_STRUCT["match"],
                      "detail": cat_detail},
            "evidence": {"score": evidence_score, "max": SCORE_STRUCT["evidence"]},
            "quantified": {"score": quant_score, "max": SCORE_STRUCT["quantified"],
                           "ratio": round(quant_ratio, 3)},
            "fit": {"score": fit_score, "max": SCORE_STRUCT["fit"]},
        },
    }


def _match_score(matches):
    """能力项匹配 60 分：类内按"必备命中 / 加分命中"的比例给分。
    命中=1.0，薄弱=0.5，缺失=0。类内分 = 类分值 × 加权命中比例。"""
    detail, total = {}, 0.0
    for cid, cat in CATEGORIES.items():
        items = [m for m in matches if m["category"] == cid]
        if not items:
            detail[cid] = {"name": cat["name"], "score": 0,
                           "max": cat["score"], "note": "JD 未涉及"}
            continue
        gained = 0.0
        for m in items:
            ratio = {"hit": 1.0, "weak": 0.5, "missing": 0.0}[m["status"]]
            # 必备项权重加倍：缺必备比缺加分更伤
            coef = 1.5 if m.get("strength") == "必备" else 1.0
            gained += ratio * coef
        max_gained = sum(1.5 if m.get("strength") == "必备" else 1.0 for m in items)
        cls = cat["score"] * gained / max_gained if max_gained else 0
        cls = round(min(cls, cat["score"]), 1)
        detail[cid] = {"name": cat["name"], "score": cls, "max": cat["score"]}
        total += cls
    return round(total, 1), detail


def _evidence_score(matches):
    """证据质量 20 分：命中项按证据等级取均值 × 20。薄弱/缺失不计入均值，
    但若命中项里混有 mention 级证据（关键词堆砌嫌疑），均值自然被拉低。"""
    hits = [m for m in matches if m["status"] == "hit" and m.get("quality")]
    if not hits:
        return 0.0
    avg = sum(EVIDENCE_LEVELS[m["quality"]]["score"] for m in hits) / len(hits)
    return round(avg * SCORE_STRUCT["evidence"], 1)


def _quantified_score(resume: str):
    """经历量化 10 分：带数字的成果行占全文非空行的比例。
    ≥40% 满分，线性折算。"""
    lines = [l for l in resume.splitlines() if l.strip()]
    if not lines:
        return 0.0, 0.0
    quant_lines = sum(1 for l in lines if _QUANT_PATTERNS.search(l))
    ratio = quant_lines / len(lines)
    return round(min(ratio / 0.4, 1.0) * SCORE_STRUCT["quantified"], 1), ratio


def _fit_score(matches):
    """岗位定制度 10 分：JD 能力项涉及的类别覆盖度 + 必备项缺失惩罚。"""
    cats_covered = {m["category"] for m in matches if m["status"] in ("hit", "weak")}
    must_missing = sum(1 for m in matches
                       if m.get("strength") == "必备" and m["status"] == "missing")
    base = len(cats_covered) / len(CATEGORIES) * SCORE_STRUCT["fit"]
    return round(max(base - must_missing * 2, 0), 1)
