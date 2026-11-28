# OfferLens —— 基于能力模型的 AI 产品岗简历诊断工具

> 只诊断，不代写。一次粘贴，三步诊断：**JD 能力解析卡 → 差距诊断报告 → 匹配度评分与行动清单**

## 项目结构

```
offerlens/
├── start.sh                  # 启动脚本（读取 .env，监听 $PORT）
├── backend/
│   ├── main.py                  # FastAPI 入口：四步诊断链路编排
│   ├── .env                     # DEEPSEEK_API_KEY（不入库）
│   └── app/
│       ├── capability_model.py  # 五类岗位能力模型 v1（核心资产）
│       ├── prompts.py           # LLM Prompt 链（抽取→匹配→诊断）+ 规则校验层
│       ├── scoring.py           # 100 分制规则评分（纯 Python，可复现、抗伪装）
│       ├── rules_demo.py        # 本地规则引擎（无 Key 时降级诊断）
│       └── llm.py               # DeepSeek 客户端（OpenAI 兼容）
└── frontend/
    └── src/App.vue           # Vue3 单页应用（响应式，构建产物由后端托管）
```

## 诊断链路（面试可讲）

| 步骤 | 执行者 | 输出 |
|------|--------|------|
| 1. JD 能力抽取 | LLM（temperature 0.2 + JSON 约束） | 输出一：解析卡（能力项 × 必备/加分 × JD 原文依据） |
| 2. 简历证据匹配 | LLM + 规则校验 | 输出二：hit/weak/missing + 证据摘句（必须锚定简历原文） |
| 3. 规则评分 | 纯 Python | 输出三前半：100 分制（能力匹配 60 / 证据质量 20 / 量化 10 / 定制度 10） |
| 4. 行动清单 | LLM | 输出三后半：3-5 条本周可执行动作（不代写） |

**三个设计原则**：可解释（每分有依据）、可复现（评分确定性 + 低温度，分差 ≤3）、抗伪装（关键词堆砌判 weak，证据质量大幅扣分）。

## 本地运行

```bash
# 1. 配置密钥（可选；无 key 自动降级为本地规则诊断模式）
echo "DEEPSEEK_API_KEY=sk-你的key" > backend/.env

# 2. 构建前端（首次）
cd frontend && pnpm install && pnpm build && cd ..

# 3. 启动
./start.sh          # 默认 8000 端口，访问 http://localhost:8000
```

## API

- `GET /api/health` → `{"status":"ok","mode":"live|demo","diagnoses": N}`
- `GET /api/stats` → 数据看板聚合统计（次数、平均分、分数分布、能力项缺失排行、前后提分对比）
- `POST /api/diagnose` `{"resume": "...", "jd": "...", "session_id": "匿名标识"}` → 诊断结果（含 jd_parse / matches / score / action_items）

隐私：简历与 JD 原文仅用于当次诊断、不落库；SQLite 只存聚合元数据
（分数、能力项状态、时间、匿名 session 标识），位于 `backend/data/diagnoses.db`（已 gitignore）。
前端页面右上角「数据看板」可查看统计；同一浏览器内改简历再诊断会自动计算提分幅度。
