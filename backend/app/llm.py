# -*- coding: utf-8 -*-
"""
LLM 客户端：DeepSeek（OpenAI 兼容接口）
======================================
设计要点（面试可讲）：
1. temperature=0.2 + JSON 输出约束 → 保证评分可复现（报告风险表第一条）；
2. 无 API key 时自动降级到本地规则引擎（rules_demo.py），产品始终可用；
3. 全链路结构化输出，由 prompts.validate_matches / scoring.py 规则层校验兜底。
"""
import json
import os
import re

import httpx

# 沙箱/企业网络环境常用系统 CA；优先用系统证书库，回退 certifi
_SYSTEM_CA = "/etc/ssl/certs/ca-certificates.crt"
VERIFY = _SYSTEM_CA if os.path.exists(_SYSTEM_CA) else True

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-chat"
TEMPERATURE = 0.2  # 低温度：同输入重复运行分差目标 ≤3 分

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "").strip()


def has_key() -> bool:
    return bool(API_KEY)


def chat(system: str, user: str, max_tokens: int = 3000) -> str:
    """调用 DeepSeek，返回纯文本。失败抛异常，由上层捕获降级。"""
    payload = {
        "model": MODEL,
        "temperature": TEMPERATURE,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {API_KEY}"}
    with httpx.Client(timeout=120, verify=VERIFY) as client:
        resp = client.post(DEEPSEEK_URL, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


def extract_json(text: str) -> dict:
    """容错解析：剥掉可能的 ```json 包裹后再解析。"""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    return json.loads(text)
