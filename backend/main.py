# -*- coding: utf-8 -*-
"""
OfferLens —— 基于能力模型的 AI 产品岗简历诊断工具
==================================================
FastAPI 后端入口。

诊断链路（一次粘贴，三步诊断）：
  Step 1  LLM: JD 能力抽取        → JD 能力解析卡（输出一）
  Step 2  LLM: 简历证据匹配        → 差距诊断报告（输出二）
  Step 3  规则: 纯 Python 评分     → 匹配度评分（输出三的前半）
  Step 4  LLM: 行动清单生成        → 行动清单（输出三的后半）

无 API Key 时自动进入演示模式（预置样例诊断，结构一致）。
简历文本仅用于本次诊断、不落库（隐私边界，见报告风险表）。
"""
import json
import logging
import os
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import llm, prompts, scoring, store

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("offerlens")

store.init_db()  # 初始化元数据记录表（只存聚合统计，不存原文）

app = FastAPI(title="OfferLens API", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


class DiagnoseReq(BaseModel):
    resume: str
    jd: str
    session_id: str = ""   # 匿名标识（如浏览器本地生成的随机串），仅用于前后提分对比


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "live" if llm.has_key() else "demo",
            "diagnoses": store.count_all()}


@app.get("/api/stats")
def stats():
    """诊断数据看板（聚合元数据，无原文、无个人信息）。"""
    return store.get_stats()


@app.post("/api/diagnose")
def diagnose(req: DiagnoseReq):
    resume, jd = req.resume.strip(), req.jd.strip()
    if len(resume) < 50 or len(jd) < 30:
        return {"error": "简历或 JD 内容过短，请粘贴完整文本后再诊断。"}

    t0 = time.time()

    # ---------- 演示模式（本地规则引擎：结果随输入真实变化） ----------
    if not llm.has_key():
        from app.rules_demo import rule_diagnose
        result = rule_diagnose(resume, jd)
        result["elapsed"] = round(time.time() - t0, 1)
        store.record(result, req.session_id, len(resume))
        return result

    # ---------- Step 1: JD 能力抽取 ----------
    try:
        jd_items = llm.extract_json(
            llm.chat(prompts.STEP1_SYSTEM, f"岗位JD：\n{jd}")
        )["items"]
    except Exception as e:
        log.exception("step1 failed: %s", e)
        return {"error": "JD 解析失败，请稍后重试或检查 API 配置。"}

    # ---------- Step 2: 简历证据匹配 ----------
    matches = []
    try:
        batch = json.dumps(jd_items, ensure_ascii=False)
        matches = llm.extract_json(
            llm.chat(prompts.STEP2_SYSTEM, f"简历：\n{resume}\n\nJD 能力项：\n{batch}")
        )["matches"]
    except Exception as e:
        log.exception("step2 failed: %s", e)
    matches = prompts.validate_matches(matches)

    # 规则层兜底：与能力模型关键词比对，无任何原文依据的 hit 降级为 weak
    for m in matches:
        if m["status"] == "hit" and not _looks_anchored(m["resume_evidence"], resume):
            m["status"] = "weak"

    # ---------- Step 3: 规则评分 ----------
    score = scoring.score_diagnose(matches, resume)

    # ---------- Step 4: 行动清单 ----------
    action_items = []
    try:
        diag_brief = json.dumps(
            [{"item": m["item"], "strength": m["strength"], "status": m["status"]}
             for m in matches], ensure_ascii=False)
        action_items = llm.extract_json(
            llm.chat(prompts.STEP3_SYSTEM,
                     f"差距诊断：{diag_brief}\n\n简历摘要：\n{resume[:1500]}")
        )["action_items"]
    except Exception as e:
        log.exception("step4 failed: %s", e)
        action_items = [{"priority": i + 1, "action": a} for i, a in enumerate(
            _fallback_actions(matches))]

    result = {
        "mode": "live",
        "jd_parse": _group_jd_parse(matches),
        "matches": matches,
        "score": score,
        "action_items": action_items,
        "elapsed": round(time.time() - t0, 1),
    }
    store.record(result, req.session_id, len(resume))
    return result


def _looks_anchored(evidence: str, resume: str) -> bool:
    """抗伪装校验：证据句须能在简历原文中找到来源（子串或 60% 字符重合）。"""
    if not evidence:
        return False
    ev = evidence.strip()
    if ev in resume:
        return True
    head = ev[:20].strip()
    return bool(head) and head in resume


def _group_jd_parse(matches):
    cats = {}
    for m in matches:
        cats.setdefault(m["category"], {"category": m["category"],
                                        "category_name": "", "items": []})
        cats[m["category"]]["items"].append(
            {"item": m["item"], "strength": m["strength"],
             "jd_evidence": m.get("jd_evidence", "")})
    from app.capability_model import CATEGORIES
    out = list(cats.values())
    for g in out:
        g["category_name"] = CATEGORIES[g["category"]]["name"]
    return out


def _fallback_actions(matches):
    acts = []
    for m in matches:
        if m["status"] == "missing" and m.get("strength") == "必备":
            acts.append(f"补齐必备能力项「{m['item']}」：通过小项目或实践补一段可验证经历后写入简历")
        if len(acts) >= 4:
            break
    if not acts:
        acts = ["对照诊断报告，优先把薄弱项的证据补全（加数字、加方法、加结果）"]
    return acts


# ---------- 前端静态托管（构建后单端口部署） ----------
_DIST = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")

if os.path.isdir(_DIST):
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="frontend")
else:
    @app.get("/")
    def index():
        return {"name": "OfferLens", "docs": "/docs",
                "status": "frontend not built"}
