/* QUANT LAB static front end: browser-only JSON reads, no API/backend. */
(() => {
  "use strict";
  const DATA_ROOT = new URL("./data/", document.baseURI);
  const cache = new Map();
  const app = document.getElementById("app");
  const navLabels = { overview: "市场总览", etfs: "ETF 市场", analysis: "市场分析", backtests: "回测与组合" };
  let manifest = null;
  let etfLatest = [];
  let marketDaily = [];
  let listState = { query: "", sort: "return_20d", direction: "desc", page: 1, pageSize: 50 };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));
  const n = value => Number.isFinite(Number(value)) ? Number(value) : null;
  const pct = value => n(value) === null ? "—" : (Number(value) * 100).toFixed(2) + "%";
  const num = (value, digits = 2) => n(value) === null ? "—" : Number(value).toLocaleString("zh-CN", { maximumFractionDigits: digits, minimumFractionDigits: digits });
  const integer = value => n(value) === null ? "—" : Math.round(Number(value)).toLocaleString("zh-CN");
  const money = value => {
    const v = n(value);
    if (v === null) return "—";
    if (v >= 1e8) return (v / 1e8).toFixed(2) + " 亿";
    if (v >= 1e4) return (v / 1e4).toFixed(1) + " 万";
    return num(v, 0);
  };
  const dateText = value => value ? String(value).slice(0, 10) : "—";
  const signClass = value => n(value) === null ? "neutral" : Number(value) > 0 ? "positive" : Number(value) < 0 ? "negative" : "neutral";
  const signPct = value => `<span class="${signClass(value)}">${pct(value)}</span>`;
  const pill = (label, type = "") => `<span class="pill ${type}">${esc(label)}</span>`;
  const latestRow = obj => {
    if (!obj || !Array.isArray(obj.fields) || !Array.isArray(obj.data) || !obj.data.length) return null;
    return Object.fromEntries(obj.fields.map((key, i) => [key, obj.data[obj.data.length - 1][i]]));
  };
  async function json(path) {
    if (cache.has(path)) return cache.get(path);
    const response = await fetch(new URL(path, DATA_ROOT), { cache: "force-cache" });
    if (!response.ok) throw new Error(`数据读取失败：${path} (${response.status})`);
    const value = await response.json();
    cache.set(path, value);
    return value;
  }
  function rows(obj) {
    return (obj?.data || []).map(row => Object.fromEntries(obj.fields.map((key, i) => [key, row[i]])));
  }
  function setTopbar(route) {
    $$(".primary-nav a").forEach(a => a.classList.toggle("active", a.dataset.nav === route));
    $$(".mobile-nav a").forEach(a => a.classList.toggle("active", a.dataset.nav === route));
    $("#breadcrumb").innerHTML = `研究工作台 <span>/</span> ${esc(navLabels[route] || "详情")}`;
  }
  function heading(title, subtitle, meta = "") {
    return `<div class="page-heading"><div><div class="eyebrow">QUANT RESEARCH / ETF</div><h1>${esc(title)}</h1><div class="page-subtitle">${esc(subtitle)}</div></div><div class="heading-meta">${meta}</div></div>`;
  }
  function kpi(label, value, foot, type = "") {
    return `<section class="card kpi"><div class="kpi-label">${esc(label)}</div><div class="kpi-value ${type}">${value}</div><div class="kpi-foot">${esc(foot || "")}</div></section>`;
  }
  function metric(label, value, type = "") {
    return `<div class="metric"><span>${esc(label)}</span><strong class="${type}">${value}</strong></div>`;
  }
  function chartSvg(values, options = {}) {
    const valid = values.map((v, i) => ({ v: n(v), i })).filter(x => x.v !== null);
    if (valid.length < 2) return `<div class="chart-empty">暂无足够的历史数据</div>`;
    const width = 920, height = options.height || 230, left = 48, right = 12, top = 12, bottom = 25;
    let min = Math.min(...valid.map(x => x.v)), max = Math.max(...valid.map(x => x.v));
    if (options.includeZero) { min = Math.min(0, min); max = Math.max(0, max); }
    if (max === min) { max += 1; min -= 1; }
    const x = i => left + (i / Math.max(1, values.length - 1)) * (width - left - right);
    const y = v => top + (max - v) / (max - min) * (height - top - bottom);
    const points = valid.map(p => `${x(p.i).toFixed(1)},${y(p.v).toFixed(1)}`).join(" ");
    const grid = [0, 1, 2, 3].map(i => {
      const v = max - (max - min) * i / 3;
      const yy = y(v);
      return `<line x1="${left}" y1="${yy}" x2="${width-right}" y2="${yy}" stroke="#edf1f4" stroke-width="1"/><text x="${left-8}" y="${yy+3}" text-anchor="end" fill="#9aa7b2" font-size="10">${esc(options.format ? options.format(v) : num(v, 2))}</text>`;
    }).join("");
    const first = options.labels?.[0] || "", last = options.labels?.[options.labels.length - 1] || "";
    return `<div class="chart"><svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(options.aria || "历史趋势图")}">
      ${grid}
      <polyline points="${points}" fill="none" stroke="${options.color || "#0d8b83"}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="${x(valid[valid.length-1].i)}" cy="${y(valid[valid.length-1].v)}" r="4" fill="${options.color || "#0d8b83"}" stroke="#fff" stroke-width="2"/>
      <text x="${left}" y="${height-5}" fill="#9aa7b2" font-size="10">${esc(first)}</text>
      <text x="${width-right}" y="${height-5}" text-anchor="end" fill="#9aa7b2" font-size="10">${esc(last)}</text>
    </svg></div>`;
  }
  function table(headers, body, minWidth = 650) {
    return `<div class="table-wrap"><table style="min-width:${minWidth}px"><thead><tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${body || `<tr><td colspan="${headers.length}" class="empty-state">暂无数据</td></tr>`}</tbody></table></div>`;
  }
  function statePill(value) {
    const v = String(value || "unknown");
    const type = v.includes("strong") ? "good" : v.includes("weak") ? "bad" : v.includes("high") ? "warn" : "";
    const labels = { strong: "强势", weak: "弱势", mixed: "混合", normal_risk: "常态风险", high_risk: "高风险", insufficient: "样本不足" };
    return pill(labels[v] || v, type);
  }

  function renderOverview() {
    const latest = marketDaily[marketDaily.length - 1] || {};
    const sorted = [...etfLatest].filter(x => n(x.return_20d) !== null).sort((a,b) => b.return_20d-a.return_20d);
    const top = sorted.slice(0, 8);
    const series = marketDaily.slice(-180);
    const labels = series.map(x => x.date);
    const dailyRows = top.map(r => `<tr>
      <td><a class="code-link" href="#/etfs/${encodeURIComponent(r.code)}">${esc(r.code)}</a><div class="subtext">${esc(r.name)}</div></td>
      <td>${esc(r.index_name || "—")}</td><td>${signPct(r.return_20d)}</td><td>${integer(r.return_20d_rank)}</td>
      <td>${pct(r.volatility_20d)}</td><td>${money(r.scale)}</td>
    </tr>`).join("");
    app.innerHTML = `
      ${heading("市场总览", "从全市场横截面观察 ETF 收益、风险和市场状态。", `最新交易日<br><strong>${dateText(latest.date)}</strong>`)}
      <div class="grid kpi-grid">
        ${kpi("ETF 样本数", integer(manifest.universe.etf_count), "当前筛选 universe")}
        ${kpi("上涨占比 · 1D", pct(latest.return_1d_advancing_ratio), `${integer(latest.return_1d_advancers)} 只上涨 / ${integer(latest.return_1d_count)} 只有效样本`, signClass(latest.return_1d_advancing_ratio))}
        ${kpi("中位收益 · 20D", pct(latest.return_20d_median), "横截面中位数", signClass(latest.return_20d_median))}
        ${kpi("中位波动 · 20D", pct(latest.volatility_20d_median), "年化波动率")}
      </div>
      <div class="grid two-col">
        <section class="card section-card">
          <div class="section-head"><div class="section-title">市场广度 · 20 日上涨比例</div><span class="section-note">最近 180 个交易日</span></div>
          ${chartSvg(series.map(x => x.return_20d_advancing_ratio), { labels, format: pct, aria: "20日上涨比例历史" })}
        </section>
        <section class="card section-card">
          <div class="section-head"><div class="section-title">当前市场状态</div>${statePill(latest.market_state)}</div>
          <div class="state-grid">
            <div class="state-item"><span>趋势状态</span><strong>${statePill(latest.trend_state)}</strong><small>样本 ${integer(latest.trend_sample_count)}</small></div>
            <div class="state-item"><span>风险状态</span><strong>${statePill(latest.risk_state)}</strong><small>有效历史 ${integer(latest.risk_history_valid_count)}</small></div>
            <div class="state-item"><span>20D 中位收益</span><strong class="${signClass(latest.return_20d_median)}">${pct(latest.return_20d_median)}</strong><small>横截面分布</small></div>
            <div class="state-item"><span>20D 中位波动</span><strong>${pct(latest.volatility_20d_median)}</strong><small>横截面分布</small></div>
            <div class="state-item"><span>上涨 / 下跌</span><strong>${integer(latest.return_1d_advancers)} / ${integer(latest.return_1d_decliners)}</strong><small>当日有效样本</small></div>
            <div class="state-item"><span>20D 日均成交额中位数</span><strong>${money(latest.amount_ma_20d_median)}</strong><small>单只 ETF</small></div>
          </div>
          <div class="notice">市场状态是规则化描述标签，不是预测信号；样本数不足时会标记为 insufficient。</div>
        </section>
      </div>
      <section class="card section-card" style="margin-top:15px">
        <div class="section-head"><div class="section-title">20 日动量领先 ETF</div><a class="back-link" href="#/etfs">查看全部 ETF →</a></div>
        ${table(["ETF","跟踪指数","20D 收益","全市场排名","20D 波动","规模"], dailyRows)}
      </section>
      <div class="notice">样本口径：当前筛选 ETF 集合，规模、跟踪指数等规则见数据定义；不是历史 point-in-time universe。${esc(latest.trend_reason || "")}</div>
    `;
  }

  function renderEtfList() {
    const query = listState.query.trim().toLowerCase();
    let items = manifest.etfs.filter(item => {
      const text = [item.code, item.name, item.index_name, item.index_code].join(" ").toLowerCase();
      return !query || text.includes(query);
    });
    const key = listState.sort;
    items.sort((a,b) => {
      const av = key === "scale" ? n(a.scale) : n(a.latest?.[key]);
      const bv = key === "scale" ? n(b.scale) : n(b.latest?.[key]);
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      return (av - bv) * (listState.direction === "asc" ? 1 : -1);
    });
    const total = items.length;
    const pages = Math.max(1, Math.ceil(total / listState.pageSize));
    listState.page = Math.min(listState.page, pages);
    const start = (listState.page - 1) * listState.pageSize;
    const pageItems = items.slice(start, start + listState.pageSize);
    const body = pageItems.map(item => {
      const r = item.latest || {};
      return `<tr>
        <td><a class="code-link" href="#/etfs/${encodeURIComponent(item.code)}">${esc(item.code)}</a><div class="subtext">${esc(item.name)}</div></td>
        <td>${esc(item.index_name || "—")}<div class="subtext">${esc(item.index_code || "")}</div></td>
        <td>${money(item.scale)}</td><td>${signPct(r.return_1d)}</td><td>${signPct(r.return_20d)}</td>
        <td>${integer(r.return_20d_rank)}</td><td>${pct(r.volatility_20d)}</td><td>${pct(r.max_drawdown_60d)}</td>
        <td>${money(r.amount_ma_20d)}</td>
      </tr>`;
    }).join("");
    app.innerHTML = `
      ${heading("ETF 市场", "当前筛选 universe 的横截面数据。支持搜索、排序和分页。", `样本 ${integer(manifest.universe.etf_count)} 只<br>特征日期 ${dateText(manifest.latest_feature_date)}`)}
      <section class="card section-card">
        <div class="section-head"><div class="section-title">ETF 列表</div><div class="section-note">缺失值不参与排名</div></div>
        <div class="toolbar" style="margin-bottom:14px">
          <input id="etf-search" class="search-input" type="search" placeholder="搜索代码、名称、指数…" value="${esc(listState.query)}">
          <select id="etf-sort" class="select-input">
            <option value="return_20d" ${key==="return_20d"?"selected":""}>按 20D 收益</option>
            <option value="return_60d" ${key==="return_60d"?"selected":""}>按 60D 收益</option>
            <option value="return_250d" ${key==="return_250d"?"selected":""}>按 250D 收益</option>
            <option value="volatility_20d" ${key==="volatility_20d"?"selected":""}>按 20D 波动</option>
            <option value="max_drawdown_60d" ${key==="max_drawdown_60d"?"selected":""}>按 60D 回撤</option>
            <option value="amount_ma_20d" ${key==="amount_ma_20d"?"selected":""}>按成交额</option>
            <option value="scale" ${key==="scale"?"selected":""}>按规模</option>
          </select>
          <button class="btn" id="sort-direction">${listState.direction==="desc"?"降序 ↓":"升序 ↑"}</button>
          <select id="page-size" class="select-input"><option value="50">每页 50</option><option value="100" ${listState.pageSize===100?"selected":""}>每页 100</option><option value="200" ${listState.pageSize===200?"selected":""}>每页 200</option></select>
        </div>
        ${table(["ETF","跟踪指数","规模","1D 收益","20D 收益","20D 全市场排名","20D 波动","60D 最大回撤","20D 日均成交额"], body, 920)}
        <div class="pagination"><span>显示 ${total ? start+1 : 0}–${Math.min(start+listState.pageSize,total)} 条，共 ${integer(total)} 条</span><div class="pagination-controls"><button class="btn" id="page-prev" ${listState.page<=1?"disabled":""}>上一页</button><span class="btn">${listState.page} / ${pages}</span><button class="btn" id="page-next" ${listState.page>=pages?"disabled":""}>下一页</button></div></div>
      </section>
      <div class="notice">排名按当前筛选 universe 的全市场横截面计算，不是同类排名；当前 ETF 成员集合并非历史 point-in-time 成分。</div>
    `;
    $("#etf-search").addEventListener("input", e => { listState.query = e.target.value; listState.page = 1; renderEtfList(); });
    $("#etf-sort").addEventListener("change", e => { listState.sort = e.target.value; listState.page = 1; renderEtfList(); });
    $("#sort-direction").addEventListener("click", () => { listState.direction = listState.direction === "desc" ? "asc" : "desc"; renderEtfList(); });
    $("#page-size").addEventListener("change", e => { listState.pageSize = Number(e.target.value); listState.page = 1; renderEtfList(); });
    $("#page-prev").addEventListener("click", () => { listState.page--; renderEtfList(); });
    $("#page-next").addEventListener("click", () => { listState.page++; renderEtfList(); });
  }
e) : n(b.latest?.[key]);
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      return (av - bv) * (listState.direction === "asc" ? 1 : -1);
    });
    const total = items.length;
    const pages = Math.max(1, Math.ceil(total / listState.pageSize));
    listState.page = Math.min(listState.page, pages);
    const start = (listState.page - 1) * listState.pageSize;
    const pageItems = items.slice(start, start + listState.pageSize);
    const body = pageItems.map(item => {
      const r = item.latest || {};
      return `<tr>
        <td><a class="code-link" href="#/etfs/${encodeURIComponent(item.code)}">${esc(item.code)}</a><div class="subtext">${esc(item.name)}</div></td>
        <td>${esc(item.index_name || "—")}<div class="subtext">${esc(item.index_code || "")}</div></td>
        <td>${money(item.scale)}</td><td>${signPct(r.return_1d)}</td><td>${signPct(r.return_20d)}</td>
        <td>${integer(r.return_20d_rank)}</td><td>${pct(r.volatility_20d)}</td><td>${pct(r.max_drawdown_60d)}</td>
        <td>${money(r.amount_ma_20d)}</td>
      </tr>`;
    }).join("");
    app.innerHTML = `
      ${heading("ETF 市场", "当前筛选 universe 的横截面数据。支持搜索、排序和分页。", `样本 ${integer(manifest.universe.etf_count)} 只<br>特征日期 ${dateText(manifest.latest_feature_date)}`)}
      <section class="card section-card">
        <div class="section-head"><div class="section-title">ETF 列表</div><div class="section-note">缺失值不参与排名</div></div>
        <div class="toolbar" style="margin-bottom:14px">
          <input id="etf-search" class="search-input" type="search" placeholder="搜索代码、名称、指数…" value="${esc(listState.query)}">
          <select id="etf-sort" class="select-input">
            <option value="return_20d" ${key==="return_20d"?"selected":""}>按 20D 收益</option>
            <option value="return_60d" ${key==="return_60d"?"selected":""}>按 60D 收益</option>
            <option value="return_250d" ${key==="return_250d"?"selected":""}>按 250D 收益</option>
            <option value="volatility_20d" ${key==="volatility_20d"?"selected":""}>按 20D 波动</option>
            <option value="max_drawdown_60d" ${key==="max_drawdown_60d"?"selected":""}>按 60D 回撤</option>
            <option value="amount_ma_20d" ${key==="amount_ma_20d"?"selected":""}>按成交额</option>
            <option value="scale" ${key==="scale"?"selected":""}>按规模</option>
          </select>
          <button class="btn" id="sort-direction">${listState.direction==="desc"?"降序 ↓":"升序 ↑"}</button>
          <select id="page-size" class="select-input"><option value="50">每页 50</option><option value="100" ${listState.pageSize===100?"selected":""}>每页 100</option><option value="200" ${listState.pageSize===200?"selected":""}>每页 200</option></select>
        </div>
        ${table(["ETF","跟踪指数","规模","1D 收益","20D 收益","20D 全市场排名","20D 波动","60D 最大回撤","20D 日均成交额"], body, 920)}
        <div class="pagination"><span>显示 ${total ? start+1 : 0}–${Math.min(start+listState.pageSize,total)} 条，共 ${integer(total)} 条</span><div class="pagination-controls"><button class="btn" id="page-prev" ${listState.page<=1?"disabled":""}>上一页</button><span class="btn">${listState.page} / ${pages}</span><button class="btn" id="page-next" ${listState.page>=pages?"disabled":""}>下一页</button></div></div>
      </section>
      <div class="notice">排名按当前筛选 universe 的全市场横截面计算，不是同类排名；当前 ETF 成员集合并非历史 point-in-time 成分。</div>
    `;
    $("#etf-search").addEventListener("input", e => { listState.query = e.target.value; listState.page = 1; renderEtfList(); });
    $("#etf-sort").addEventListener("change", e => { listState.sort = e.target.value; listState.page = 1; renderEtfList(); });
    $("#sort-direction").addEventListener("click", () => { listState.direction = listState.direction === "desc" ? "asc" : "desc"; renderEtfList(); });
    $("#page-size").addEventListener("change", e => { listState.pageSize = Number(e.target.value); listState.page = 1; renderEtfList(); });
    $("#page-prev").addEventListener("click", () => { listState.page--; renderEtfList(); });
    $("#page-next").addEventListener("click", () => { listState.page++; renderEtfList(); });
  }

  async function renderEtfDetail(code) {
    const item = manifest.etfs.find(x => x.code === code);
    if (!item) { app.innerHTML = `<div class="error-state">找不到 ETF：${esc(code)} <p><a class="back-link" href="#/etfs">返回列表</a></p></div>`; return; }
    app.innerHTML = `<div class="loading-state"><div class="loader"></div><p>正在载入 ${esc(code)} 的历史数据…</p></div>`;
    const [klineObj, featureObj, peObj, pbObj, psObj] = await Promise.all([
      json(item.kline_path), json(item.feature_path),
      item.valuation_paths.PE ? json(item.valuation_paths.PE) : Promise.resolve(null),
      item.valuation_paths.PB ? json(item.valuation_paths.PB) : Promise.resolve(null),
      item.valuation_paths.PS ? json(item.valuation_paths.PS) : Promise.resolve(null)
    ]);
    const klines = rows(klineObj), features = rows(featureObj);
    const latest = item.latest || {};
    const valuation = { PE: peObj ? rows(peObj) : [], PB: pbObj ? rows(pbObj) : [], PS: psObj ? rows(psObj) : [] };
    const recent = klines.slice(-250);
    const featureRecent = features.slice(-250);
    const priceChart = chartSvg(recent.map(x => x.close), { labels: [recent[0]?.date, recent[recent.length-1]?.date], aria: "ETF 收盘价历史" });
    const returnChart = chartSvg(featureRecent.map(x => x.return_20d), { labels: [featureRecent[0]?.date, featureRecent[featureRecent.length-1]?.date], format: pct, aria: "20日收益历史" });
    const valCards = ["PE","PB","PS"].map(kind => {
      const rowsVal = valuation[kind];
      const last = rowsVal[rowsVal.length-1];
      return `<div class="state-item"><span>${kind} 估值</span><strong>${last ? num(last.value, 3) : "—"}</strong><small>历史分位 ${last ? pct(last.historical_percentile) : "—"}</small></div>`;
    }).join("");
    const featureFields = [
      ["1 日收益","return_1d",pct],["5 日收益","return_5d",pct],["20 日收益","return_20d",pct],
      ["60 日收益","return_60d",pct],["120 日收益","return_120d",pct],["250 日收益","return_250d",pct],
      ["20 日波动","volatility_20d",pct],["60 日波动","volatility_60d",pct],["250 日波动","volatility_250d",pct],
      ["20 日最大回撤","max_drawdown_20d",pct],["60 日最大回撤","max_drawdown_60d",pct],["250 日最大回撤","max_drawdown_250d",pct],
      ["20 日成交额均值","amount_ma_20d",money],["20/60 日成交额比","amount_ratio_20d_60d",num],
      ["PE 历史分位","pe_percentile",pct],["PB 历史分位","pb_percentile",pct],["PS 历史分位","ps_percentile",pct]
    ];
    const featureMetrics = featureFields.map(([label,key,fmt]) => metric(label, fmt(latest[key]), signClass(["return_1d","return_5d","return_20d","return_60d","return_120d","return_250d","max_drawdown_20d","max_drawdown_60d","max_drawdown_250d"].includes(key) ? latest[key] : null))).join("");
    app.innerHTML = `
      ${heading(item.name || item.code, `${item.code} · ${item.index_name || "指数未标注"} · ${item.index_code || ""}`, `<a class="back-link" href="#/etfs">← 返回 ETF 列表</a><br>数据日期 ${dateText(latest.feature_date)}`)}
      <div class="grid kpi-grid">
        ${kpi("20D 收益", pct(latest.return_20d), `全市场排名 ${integer(latest.return_20d_rank)}`, signClass(latest.return_20d))}
        ${kpi("60D 收益", pct(latest.return_60d), `全市场排名 ${integer(latest.return_60d_rank)}`, signClass(latest.return_60d))}
        ${kpi("20D 波动", pct(latest.volatility_20d), `60D 波动 ${pct(latest.volatility_60d)}`)}
        ${kpi("规模", money(item.scale), `20D 日均成交额 ${money(latest.amount_ma_20d)}`)}
      </div>
      <div class="grid two-col">
        <section class="card section-card"><div class="section-head"><div class="section-title">前复权收盘价</div><span class="section-note">最近 250 个交易日</span></div>${priceChart}</section>
        <section class="card section-card"><div class="section-head"><div class="section-title">20 日收益率</div><span class="section-note">历史特征序列</span></div>${returnChart}</section>
      </div>
      <section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">最新特征快照</div><span class="section-note">日期 ${dateText(latest.feature_date)}</span></div><div class="metric-list">${featureMetrics}</div></section>
      <section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">跟踪指数估值</div><span class="section-note">${esc(item.index_name || "")} · ${esc(item.index_code || "")}</span></div><div class="state-grid">${valCards}</div><div class="subtext" style="margin-top:12px">估值数据按跟踪指数关联；ETF 自身历史溢价率等无数据项不作推算。</div></section>
    `;
  }
