# -*- coding: utf-8 -*-
"""
诊断元数据记录层（隐私优先）
============================
只记录"诊断行为的元数据"，绝不存储简历/JD 原文或个人身份信息：

记录：诊断时间、模式(live/demo)、用时、总分/等级/四维分数、
      各能力项状态(hit/weak/missing)、JD 涉及的能力类别、简历长度
不记录：简历原文、JD 原文、姓名/学校/联系方式等任何可识别信息

设计理由（面试可讲）：
- 商业产品的简历诊断工具普遍面临隐私质疑，我们从一开始就把"数据最小化"
  写进架构——只存聚合统计，不存原始文本；
- 但聚合数据恰好支撑验证计划的三层指标：试用量、提分幅度、共性短板排行；
- 这样"隐私边界"和"数据驱动"不是二选一，而是用架构设计同时满足。

存储：SQLite 单文件，位于 backend/data/diagnoses.db（已 gitignore）。
"""
import json
import os
import sqlite3
from collections import Counter
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "diagnoses.db")


def _connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS diagnoses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                mode TEXT NOT NULL,
                elapsed REAL,
                total REAL,
                grade TEXT,
                match_score REAL,
                evidence_score REAL,
                quantified_score REAL,
                fit_score REAL,
                statuses TEXT,        -- JSON: {"hit": n, "weak": n, "missing": n}
                missing_items TEXT,   -- JSON: [能力项名]
                weak_items TEXT,
                jd_categories TEXT,   -- JSON: [类别名]
                resume_len INTEGER,
                session_id TEXT       -- 匿名会话标识（仅用于前后对比，非个人信息）
            )
        """)


def record(result: dict, session_id: str = "", resume_len: int = 0):
    """记录一次诊断的元数据——绝不传入简历/JD 原文。"""
    score = result.get("score", {})
    matches = result.get("matches", [])
    statuses = Counter(m["status"] for m in matches)
    init_db()
    with _connect() as conn:
        conn.execute("""
            INSERT INTO diagnoses
            (ts, mode, elapsed, total, grade, match_score, evidence_score,
             quantified_score, fit_score, statuses, missing_items, weak_items,
             jd_categories, resume_len, session_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(timespec="seconds"),
            result.get("mode", "unknown"),
            result.get("elapsed"),
            score.get("total"),
            score.get("grade"),
            score.get("breakdown", {}).get("match", {}).get("score"),
            score.get("breakdown", {}).get("evidence", {}).get("score"),
            score.get("breakdown", {}).get("quantified", {}).get("score"),
            score.get("breakdown", {}).get("fit", {}).get("score"),
            json.dumps(dict(statuses), ensure_ascii=False),
            json.dumps([m["item"] for m in matches if m["status"] == "missing"], ensure_ascii=False),
            json.dumps([m["item"] for m in matches if m["status"] == "weak"], ensure_ascii=False),
            json.dumps([g["category_name"] for g in result.get("jd_parse", [])], ensure_ascii=False),
            resume_len,
            session_id,
        ))


def get_stats():
    """聚合统计：总量、模式分布、分数分布、能力项缺失/薄弱排行、会话提分对比。"""
    init_db()
    with _connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM diagnoses ORDER BY id")]

    if not rows:
        return {"total": 0, "message": "还没有诊断记录"}

    totals = [r["total"] for r in rows if r["total"] is not None]
    grade_dist = Counter(r["grade"] for r in rows if r["grade"])
    mode_dist = Counter(r["mode"] for r in rows)

    missing_counter, weak_counter = Counter(), Counter()
    for r in rows:
        for item in json.loads(r["missing_items"] or "[]"):
            missing_counter[item] += 1
        for item in json.loads(r["weak_items"] or "[]"):
            weak_counter[item] += 1

    # 分数分布（10 分一档）
    buckets = Counter(int(t // 10) * 10 for t in totals)

    # 匿名会话前后对比：同一 session_id 的多次诊断，取首次与末次
    sessions = {}
    for r in rows:
        if r["session_id"] and r["total"] is not None:
            sessions.setdefault(r["session_id"], []).append(r["total"])
    paired = [{"first": v[0], "last": v[-1], "delta": round(v[-1] - v[0], 1)}
              for v in sessions.values() if len(v) >= 2]

    return {
        "total": len(rows),
        "mode_dist": dict(mode_dist),
        "avg_score": round(sum(totals) / len(totals), 1) if totals else None,
        "max_score": max(totals) if totals else None,
        "min_score": min(totals) if totals else None,
        "grade_dist": dict(grade_dist),
        "score_buckets": {f"{k}-{k+9}": v for k, v in sorted(buckets.items())},
        "missing_top": missing_counter.most_common(8),
        "weak_top": weak_counter.most_common(8),
        "paired_sessions": paired,
        "avg_delta": round(sum(p["delta"] for p in paired) / len(paired), 1) if paired else None,
        "recent": [
            {"ts": r["ts"], "total": r["total"], "grade": r["grade"], "mode": r["mode"]}
            for r in rows[-10:][::-1]
        ],
    }


def count_all():
    init_db()
    with _connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM diagnoses").fetchone()[0]
