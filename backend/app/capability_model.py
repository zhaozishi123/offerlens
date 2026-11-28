# -*- coding: utf-8 -*-
"""
OfferLens 岗位能力模型 v1
=========================
这是产品的核心资产：AI 产品经理岗位的能力模型。

v1 来源：基于公开渠道（牛客/实习僧/BOSS直聘）的 AI 产品岗 JD 公开资料的
初步归纳，五类结构是报告中的初始假设。后续由作者人工标注 50 份真实 JD
后替换升级（见项目报告第四节四步归纳法）。

设计要点（面试可讲）：
1. 每个能力项带 weight（类内权重）与 strength（必备/加分），
   抽取层输出的能力项必须映射到本模型的 category，评分才可解释；
2. KEYWORDS 用于规则层的"关键词堆砌拦截"：简历仅出现关键词
   而无证据描述时，证据质量降级。
"""

# 五大类及全链路分值权重（满分 100 的分配，见项目报告 5.2）
CATEGORIES = {
    "ai_tech": {
        "name": "AI 技术理解",
        "score": 10,  # 该类在"能力项匹配 60 分"中的占比
        "description": "对大模型原理、RAG、Agent 机制等 AI 技术边界的理解",
        "items": [
            {"name": "大模型原理与能力边界", "strength": "必备", "weight": 0.4,
             "keywords": ["大模型", "LLM", "token", "上下文", "幻觉", "微调", "预训练"]},
            {"name": "RAG / 检索增强", "strength": "加分", "weight": 0.3,
             "keywords": ["RAG", "检索增强", "向量", "embedding", "知识库", "语义检索"]},
            {"name": "Agent / 智能体机制", "strength": "加分", "weight": 0.3,
             "keywords": ["Agent", "智能体", "工作流", "工具调用", "function call", "记忆机制", "多轮规划"]},
        ],
    },
    "ai_practice": {
        "name": "AI 应用实践",
        "score": 20,
        "description": "Prompt 工程、AI 应用工作流搭建与落地经验",
        "items": [
            {"name": "Prompt 工程", "strength": "必备", "weight": 0.35,
             "keywords": ["Prompt", "提示词", "人设", "System Prompt", "few-shot", "结构化输出"]},
            {"name": "AI 应用/智能体搭建", "strength": "必备", "weight": 0.35,
             "keywords": ["Dify", "Coze", "LangChain", "智能体平台", "应用搭建", "API 接入", "MCP"]},
            {"name": "AI 产品落地闭环", "strength": "加分", "weight": 0.3,
             "keywords": ["上线", "迭代", "闭环", "落地", "灰度", "A/B", "内测"]},
        ],
    },
    "product": {
        "name": "产品基本功",
        "score": 15,
        "description": "需求分析、PRD、原型、竞品分析等产品基础能力",
        "items": [
            {"name": "需求分析与用户研究", "strength": "必备", "weight": 0.35,
             "keywords": ["需求分析", "用户调研", "访谈", "问卷", "用户画像", "痛点"]},
            {"name": "PRD / 原型输出", "strength": "必备", "weight": 0.35,
             "keywords": ["PRD", "需求文档", "原型", "Axure", "Figma", "墨刀", "流程图"]},
            {"name": "竞品与行业分析", "strength": "加分", "weight": 0.3,
             "keywords": ["竞品分析", "市场分析", "行业调研", "差异化", "定位"]},
        ],
    },
    "user_data": {
        "name": "用户与数据思维",
        "score": 10,
        "description": "数据驱动决策、指标设计与用户洞察能力",
        "items": [
            {"name": "数据驱动决策", "strength": "必备", "weight": 0.5,
             "keywords": ["留存", "转化", "数据分析", "指标", "AB测试", "埋点", "复盘"]},
            {"name": "用户洞察与验证", "strength": "加分", "weight": 0.5,
             "keywords": ["用户反馈", "回访", "验证", "访谈", "流失", "归因"]},
        ],
    },
    "soft_ethics": {
        "name": "软素质与职业伦理",
        "score": 5,
        "description": "沟通协作、owner 意识与 AI 安全边界意识",
        "items": [
            {"name": "协作与推动力", "strength": "必备", "weight": 0.6,
             "keywords": ["协作", "跨部门", "推动", "沟通", "负责人", "主导", "协调"]},
            {"name": "AI 安全与伦理意识", "strength": "加分", "weight": 0.4,
             "keywords": ["安全边界", "伦理", "合规", "隐私", "风险", "兜底", "降级"]},
        ],
    },
}

# 证据质量等级（证据质量 20 分的给分依据，见报告 5.2）
EVIDENCE_LEVELS = {
    "quantified": {"label": "量化结果", "score": 1.0},
    "described":  {"label": "完整经历描述", "score": 0.7},
    "mention":    {"label": "仅提及关键词", "score": 0.3},
}

# 四维度分值（能力项匹配 60 / 证据质量 20 / 量化程度 10 / 岗位定制度 10）
SCORE_STRUCT = {"match": 60, "evidence": 20, "quantified": 10, "fit": 10}

# 等级划分（见报告 5.2）
def grade_of(total: float) -> str:
    if total >= 85:
        return "强匹配"
    if total >= 70:
        return "有竞争力"
    if total >= 55:
        return "需针对性修改"
    return "差距显著"
