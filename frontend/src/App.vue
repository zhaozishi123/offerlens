<template>
  <div class="wrap">
    <!-- 顶栏 -->
    <header class="hero">
      <div class="brand">
        <span class="logo">OfferLens</span>
        <span class="tagline">基于能力模型的 AI 产品岗简历诊断 · 只诊断，不代写</span>
      </div>
      <div class="top-actions">
        <span class="mode-badge" :class="mode">{{ mode === 'live' ? '实时诊断' : '演示模式' }}</span>
        <button class="tab-btn" :class="{active: view === 'diagnose'}" @click="view = 'diagnose'">诊断</button>
        <button class="tab-btn" :class="{active: view === 'stats'}" @click="view = 'stats'; loadStats()">数据看板</button>
      </div>
    </header>

    <!-- 数据看板视图 -->
    <section v-if="view === 'stats'" class="result">
      <div class="card">
        <h2>数据看板 <small>仅聚合元数据，不含简历原文</small></h2>
        <p v-if="stats.loading" class="meta">加载中…</p>
        <template v-else-if="stats.total">
          <div class="stat-cards">
            <div class="stat-card"><b>{{ stats.total }}</b><span>累计诊断</span></div>
            <div class="stat-card"><b>{{ stats.avg_score }}</b><span>平均匹配分</span></div>
            <div class="stat-card"><b>{{ stats.avg_delta === null ? '—' : '+' + stats.avg_delta }}</b><span>改后平均提分</span></div>
            <div class="stat-card"><b>{{ stats.paired_sessions.length }}</b><span>前后对比组数</span></div>
          </div>
          <h3>能力项缺失排行 <small>大家的共性短板</small></h3>
          <div class="rank" v-for="(v, i) in stats.missing_top" :key="v[0]">
            <span class="rank-no">{{ i + 1 }}</span>
            <span class="rank-name">{{ v[0] }}</span>
            <div class="bar"><i :style="{width: (v[1]/stats.total*100)+'%'}"></i></div>
            <span class="rank-val">{{ v[1] }} 人</span>
          </div>
          <p v-if="!stats.missing_top.length" class="meta">暂无缺失记录</p>
          <h3>分数分布</h3>
          <div class="rank" v-for="(v, k) in stats.score_buckets" :key="k">
            <span class="rank-name">{{ k }} 分</span>
            <div class="bar"><i :style="{width: (v/stats.total*100)+'%'}"></i></div>
            <span class="rank-val">{{ v }} 次</span>
          </div>
          <h3>最近诊断</h3>
          <table class="recent">
            <thead><tr><th>时间</th><th>总分</th><th>等级</th><th>模式</th></tr></thead>
            <tbody>
              <tr v-for="r in stats.recent" :key="r.ts"><td>{{ r.ts }}</td><td>{{ r.total }}</td><td>{{ r.grade }}</td><td>{{ r.mode }}</td></tr>
            </tbody>
          </table>
          <p class="meta">数据仅含聚合统计：分数、能力项状态、时间。不存储简历/JD 原文与个人信息。</p>
        </template>
        <p v-else class="meta">还没有诊断记录。去做一次诊断后，数据会自动出现在这里。</p>
      </div>
    </section>

    <!-- 诊断视图 -->
    <template v-else>
    <!-- 输入区 -->
    <section class="input-area">
      <div class="input-box">
        <label>① 粘贴你的简历（纯文本）</label>
        <textarea v-model="resume" rows="10" placeholder="把简历内容复制粘贴到这里…（仅用于本次诊断，不存储）"></textarea>
      </div>
      <div class="input-box">
        <label>② 粘贴目标岗位 JD</label>
        <textarea v-model="jd" rows="10" placeholder="把岗位 JD 复制粘贴到这里…"></textarea>
      </div>
      <button class="btn" @click="run" :disabled="loading || !resume || !jd">
        {{ loading ? '诊断中…（约 20-40 秒）' : '开始诊断' }}
      </button>
      <p v-if="error" class="error">{{ error }}</p>
    </section>

    <!-- 结果区 -->
    <section v-if="result" class="result">
      <div v-if="result.notice" class="notice">{{ result.notice }}</div>

      <!-- 输出三：匹配度评分 -->
      <div class="card score-card">
        <h2>匹配度评分</h2>
        <div class="score-flex">
          <div class="score-main">
            <div class="score-num" :class="gradeClass">{{ result.score.total }}</div>
            <div class="score-grade">{{ result.score.grade }}</div>
            <div class="score-note">满分 100 · 同一输入重复运行分差 ≤3</div>
          </div>
          <div class="score-dims">
            <div class="dim" v-for="d in dims" :key="d.key">
              <span class="dim-name">{{ d.name }}</span>
              <div class="bar"><i :style="{width: pct(d)}" :class="d.key"></i></div>
              <span class="dim-val">{{ d.score }}/{{ d.max }}</span>
            </div>
          </div>
        </div>
        <div class="cat-grid">
          <div class="cat" v-for="(c, cid) in result.score.breakdown.match.detail" :key="cid">
            <span class="cat-name">{{ c.name }}</span>
            <div class="bar small"><i :style="{width: (c.score/c.max*100)+'%'}"></i></div>
            <span class="cat-val">{{ c.score }}/{{ c.max }}</span>
          </div>
        </div>
      </div>

      <!-- 输出一：JD 能力解析卡 -->
      <div class="card">
        <h2>① JD 能力解析卡 <small>这个岗位到底在考什么</small></h2>
        <div class="jd-group" v-for="g in result.jd_parse" :key="g.category">
          <h3>{{ g.category_name }}</h3>
          <div class="jd-item" v-for="it in g.items" :key="it.item">
            <span class="strength" :class="it.strength === '必备' ? 'must' : 'plus'">{{ it.strength }}</span>
            <b>{{ it.item }}</b>
            <em>“{{ it.jd_evidence }}”</em>
          </div>
        </div>
      </div>

      <!-- 输出二：差距诊断报告 -->
      <div class="card">
        <h2>② 差距诊断报告 <small>命中 / 薄弱 / 缺失</small></h2>
        <div class="match-group" v-for="s in ['hit','weak','missing']" :key="s">
          <h3 :class="s">{{ {hit:'✓ 命中', weak:'△ 薄弱（有表述但证据不足）', missing:'✕ 缺失'}[s] }}</h3>
          <div class="match" v-for="m in byStatus(s)" :key="m.item">
            <div class="match-head">
              <span class="strength" :class="m.strength === '必备' ? 'must' : 'plus'">{{ m.strength }}</span>
              <b>{{ m.item }}</b>
              <span class="q" v-if="m.quality">{{ qualityLabel[m.quality] }}</span>
            </div>
            <p v-if="m.resume_evidence">简历证据：<em>“{{ m.resume_evidence }}”</em></p>
            <p v-else>简历中未找到相关内容。</p>
            <p class="sug" v-if="m.suggestion">建议：{{ m.suggestion }}</p>
          </div>
          <p v-if="!byStatus(s).length" class="empty">无</p>
        </div>
        <p class="ethics">⚖️ 本工具只指出「改什么、去哪改」，不生成改写文本——怎么改，是你自己的表达。</p>
      </div>

      <!-- 输出三：行动清单 -->
      <div class="card">
        <h2>③ 行动清单 <small>本周可执行</small></h2>
        <ol class="actions">
          <li v-for="a in result.action_items" :key="a.priority">{{ a.action }}</li>
        </ol>
      </div>

      <p class="meta">本次诊断用时 {{ result.elapsed }}s · 简历未存储，刷新即清除</p>
    </section>

    <footer>OfferLens · 能力模型来自 50 份 AI 产品岗 JD 归纳 · 评分规则可解释、可复现、抗关键词堆砌</footer>
    </template>
  </div>
</template>

<script>
export default {
  name: 'App',
  data() {
    return {
      resume: '', jd: '', loading: false, error: '', result: null, mode: 'demo',
      view: 'diagnose',
      stats: { total: 0, loading: false },
      sessionId: '',
      qualityLabel: { quantified: '量化结果', described: '经历描述', mention: '仅关键词' },
    }
  },
  mounted() {
    // 匿名 session 标识：仅用于"修改前后提分对比"，不含任何个人信息
    try {
      this.sessionId = localStorage.getItem('offerlens_session') || ''
      if (!this.sessionId) {
        this.sessionId = 's' + Date.now() + Math.random().toString(36).slice(2, 8)
        localStorage.setItem('offerlens_session', this.sessionId)
      }
    } catch (e) { this.sessionId = '' }
  },
  computed: {
    dims() {
      const b = this.result?.score?.breakdown || {}
      return [
        { key: 'match', name: '能力项匹配', score: b.match?.score ?? 0, max: b.match?.max ?? 60 },
        { key: 'evidence', name: '证据质量', score: b.evidence?.score ?? 0, max: b.evidence?.max ?? 20 },
        { key: 'quantified', name: '经历量化', score: b.quantified?.score ?? 0, max: b.quantified?.max ?? 10 },
        { key: 'fit', name: '岗位定制', score: b.fit?.score ?? 0, max: b.fit?.max ?? 10 },
      ]
    },
    gradeClass() {
      const t = this.result?.score?.total ?? 0
      return t >= 85 ? 'g-strong' : t >= 70 ? 'g-good' : t >= 55 ? 'g-mid' : 'g-low'
    },
  },
  methods: {
    byStatus(s) { return (this.result.matches || []).filter(m => m.status === s) },
    pct(d) { return Math.min(d.score / d.max * 100, 100) + '%' },
    async run() {
      this.loading = true; this.error = ''; this.result = null
      try {
        const r = await fetch('/api/diagnose', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ resume: this.resume, jd: this.jd, session_id: this.sessionId }),
        })
        const data = await r.json()
        if (data.error) this.error = data.error
        else { this.result = data; this.mode = data.mode }
        if (data.matches) for (const m of data.matches) { if (!m.suggestion) m.suggestion = this.fallbackSug(m) }
      } catch (e) {
        this.error = '网络错误，请稍后重试。'
      } finally { this.loading = false }
    },
    fallbackSug(m) {
      if (m.status === 'hit') return '保持现有表述，面试时确保能讲出证据细节。'
      if (m.status === 'weak') return '补充具体数字、方法或结果，把「做过」升级为「做出效果」。'
      return '简历完全缺失该项：优先补充可验证的项目或实践经历，再写入简历。'
    },
    async loadStats() {
      this.stats.loading = true
      try {
        const r = await fetch('/api/stats')
        this.stats = await r.json()
      } catch (e) {
        this.stats = { total: 0, message: '加载失败' }
      } finally {
        this.stats.loading = false
      }
    },
  },
}
</script>

<style>
:root {
  --primary: #4f46e5; --primary-soft: #eef2ff;
  --ink: #1e293b; --sub: #64748b; --line: #e2e8f0; --bg: #f8fafc;
  --hit: #16a34a; --weak: #d97706; --missing: #dc2626;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif; background: var(--bg); color: var(--ink); }
.wrap { max-width: 880px; margin: 0 auto; padding: 24px 16px 60px; }

.hero { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; flex-wrap: wrap; gap: 8px; }
.logo { font-size: 26px; font-weight: 800; color: var(--primary); letter-spacing: -0.5px; }
.tagline { color: var(--sub); font-size: 13px; margin-left: 10px; }
.mode-badge { font-size: 12px; padding: 4px 12px; border-radius: 999px; }
.mode-badge.live { background: #dcfce7; color: #15803d; }
.mode-badge.demo { background: #fef3c7; color: #b45309; }

.top-actions { display: flex; align-items: center; gap: 8px; }
.tab-btn { border: 1px solid var(--line); background: #fff; color: var(--sub); border-radius: 8px; padding: 5px 14px; font-size: 13px; cursor: pointer; }
.tab-btn.active { background: var(--primary); color: #fff; border-color: var(--primary); }
.stat-cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 18px; }
.stat-card { background: var(--primary-soft); border-radius: 10px; padding: 14px; text-align: center; }
.stat-card b { display: block; font-size: 26px; color: var(--primary); }
.stat-card span { font-size: 12px; color: var(--sub); }
.rank { display: flex; align-items: center; gap: 10px; margin: 8px 0; font-size: 13px; }
.rank-no { width: 20px; height: 20px; border-radius: 50%; background: var(--primary-soft); color: var(--primary); text-align: center; line-height: 20px; font-size: 11px; }
.rank-name { width: 160px; }
.rank .bar { max-width: 300px; }
.rank-val { width: 60px; text-align: right; color: var(--sub); }
.recent { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 6px; }
.recent th, .recent td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); }
.recent th { color: var(--sub); font-weight: 500; }

.input-area { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.input-box label { display: block; font-size: 14px; font-weight: 600; margin-bottom: 6px; }
textarea { width: 100%; border: 1px solid var(--line); border-radius: 10px; padding: 12px; font-size: 13px; line-height: 1.6; resize: vertical; font-family: inherit; }
textarea:focus { outline: 2px solid var(--primary-soft); border-color: var(--primary); }
.btn { grid-column: 1 / -1; background: var(--primary); color: #fff; border: none; border-radius: 10px; padding: 13px; font-size: 16px; font-weight: 700; cursor: pointer; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.error { grid-column: 1 / -1; color: var(--missing); font-size: 13px; }

.notice { background: #fef3c7; color: #92400e; border-radius: 10px; padding: 10px 14px; font-size: 13px; margin-bottom: 14px; }
.card { background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 20px; margin-top: 14px; }
.card h2 { font-size: 17px; margin-bottom: 14px; }
.card h2 small { color: var(--sub); font-weight: 400; font-size: 13px; margin-left: 6px; }
.card h3 { font-size: 14px; margin: 12px 0 8px; }

.score-flex { display: flex; gap: 28px; align-items: center; flex-wrap: wrap; }
.score-num { font-size: 56px; font-weight: 800; line-height: 1; }
.g-strong { color: var(--hit); } .g-good { color: #2563eb; } .g-mid { color: var(--weak); } .g-low { color: var(--missing); }
.score-grade { font-size: 15px; font-weight: 600; margin-top: 6px; }
.score-note { font-size: 12px; color: var(--sub); margin-top: 4px; }
.score-dims { flex: 1; min-width: 240px; }
.dim { display: flex; align-items: center; gap: 10px; margin: 7px 0; font-size: 13px; }
.dim-name { width: 76px; color: var(--sub); }
.bar { flex: 1; height: 8px; background: var(--line); border-radius: 99px; overflow: hidden; }
.bar i { display: block; height: 100%; background: var(--primary); border-radius: 99px; }
.dim-val { width: 52px; text-align: right; font-variant-numeric: tabular-nums; }
.cat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 24px; margin-top: 16px; padding-top: 14px; border-top: 1px dashed var(--line); }
.cat { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.cat-name { width: 96px; color: var(--sub); }
.cat-val { width: 60px; text-align: right; }

.jd-group { margin-bottom: 8px; }
.jd-item { display: flex; align-items: baseline; gap: 8px; padding: 6px 0; font-size: 13.5px; flex-wrap: wrap; }
.jd-item em { color: var(--sub); font-style: normal; font-size: 12.5px; }
.strength { font-size: 11px; padding: 1px 8px; border-radius: 99px; white-space: nowrap; }
.strength.must { background: #fee2e2; color: #b91c1c; }
.strength.plus { background: #dbeafe; color: #1d4ed8; }

.match { border-left: 3px solid var(--line); padding: 6px 0 6px 12px; margin: 10px 0; }
.match p { font-size: 13px; color: var(--sub); margin-top: 4px; }
.match em { color: var(--ink); font-style: normal; }
.match-head { display: flex; align-items: center; gap: 8px; }
.q { font-size: 11px; color: var(--sub); border: 1px solid var(--line); padding: 1px 6px; border-radius: 6px; }
.sug { color: var(--primary) !important; }
.match-group h3.hit { color: var(--hit); } .match-group h3.weak { color: var(--weak); } .match-group h3.missing { color: var(--missing); }
.empty { color: var(--sub); font-size: 13px; }
.ethics { margin-top: 12px; font-size: 12.5px; color: var(--sub); background: var(--primary-soft); padding: 10px 12px; border-radius: 8px; }

.actions { padding-left: 22px; }
.actions li { font-size: 14px; line-height: 1.7; margin: 6px 0; }
.meta { text-align: center; color: var(--sub); font-size: 12px; margin-top: 18px; }
footer { text-align: center; color: var(--sub); font-size: 12px; margin-top: 30px; }

@media (max-width: 640px) {
  .input-area { grid-template-columns: 1fr; }
  .cat-grid { grid-template-columns: 1fr; }
  .score-num { font-size: 42px; }
  .stat-cards { grid-template-columns: 1fr 1fr; }
  .rank-name { width: 110px; }
}
</style>
