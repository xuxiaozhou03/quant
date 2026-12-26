(() => {
  "use strict";
  const root = new URL("./data/", document.baseURI);
  const cache = new Map();
  const app = document.getElementById("app");
  const $ = (s) => document.querySelector(s);
  let manifest, latestEtfs = [], market = [], indexValuations = [];
  let state = { q: "", sort: "return_20d", dir: -1, page: 1, size: 50 };
  let analysisStart = "", analysisEnd = "";

  const esc = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const number = v => v == null || !Number.isFinite(Number(v)) ? null : Number(v);
  const pct = v => number(v) == null ? "—" : (Number(v) * 100).toFixed(2) + "%";
  const fmt = (v,d=2) => number(v) == null ? "—" : Number(v).toLocaleString("zh-CN",{minimumFractionDigits:d,maximumFractionDigits:d});
  const integer = v => number(v) == null ? "—" : Math.round(Number(v)).toLocaleString("zh-CN");
  const money = v => { const x=number(v); return x==null?"—":x>=1e8?(x/1e8).toFixed(2)+" 亿":x>=1e4?(x/1e4).toFixed(1)+" 万":fmt(x,0); };
  const date = v => v ? String(v).slice(0,10) : "—";
  const cls = v => number(v)==null?"neutral":Number(v)>0?"positive":Number(v)<0?"negative":"neutral";
  const p = v => '<span class="'+cls(v)+'">'+pct(v)+'</span>';
  const rows = o => (o.data||[]).map(a=>Object.fromEntries(o.fields.map((k,i)=>[k,a[i]])));
  async function get(path) {
    if(cache.has(path)) return cache.get(path);
    const response=await fetch(new URL(path,root),{cache:"force-cache"});
    if(!response.ok) throw new Error("读取数据失败："+path+" ("+response.status+")");
    const value=await response.json(); cache.set(path,value); return value;
  }
  function heading(title,sub,meta) {
    return '<div class="page-heading"><div><div class="eyebrow">QUANT RESEARCH / ETF</div><h1>'+esc(title)+'</h1><div class="page-subtitle">'+esc(sub)+'</div></div><div class="heading-meta">'+(meta||"")+'</div></div>';
  }
  function kpi(label,value,foot,type) {
    return '<section class="card kpi"><div class="kpi-label">'+esc(label)+'</div><div class="kpi-value '+(type||"")+'">'+value+'</div><div class="kpi-foot">'+esc(foot||"")+'</div></section>';
  }
  function metric(label,value) {
    return '<div class="metric"><span>'+esc(label)+'</span><strong>'+value+'</strong></div>';
  }
  function pill(v) {
    const labels={strong:"强势",weak:"弱势",mixed:"混合",normal_risk:"常态风险",high_risk:"高风险",insufficient:"样本不足"};
    const s=String(v||"unknown"), c=s.indexOf("strong")>=0?"good":s.indexOf("weak")>=0?"bad":s.indexOf("high")>=0?"warn":"";
    return '<span class="pill '+c+'">'+esc(labels[s]||s)+'</span>';
  }
  function chart(values,labels,color,formatter) {
    const valid=values.map((v,i)=>({v:number(v),i})).filter(x=>x.v!==null);
    if(valid.length<2) return '<div class="chart-empty">暂无足够历史数据</div>';
    const W=920,H=220,L=50,R=12,T=12,B=24;
    let min=Math.min.apply(null,valid.map(x=>x.v)),max=Math.max.apply(null,valid.map(x=>x.v));
    if(max===min){max+=1;min-=1;}
    const x=i=>L+i/Math.max(1,values.length-1)*(W-L-R);
    const y=v=>T+(max-v)/(max-min)*(H-T-B);
    const points=valid.map(a=>x(a.i).toFixed(1)+","+y(a.v).toFixed(1)).join(" ");
    let grid="";
    for(let i=0;i<4;i++){const v=max-(max-min)*i/3,yy=y(v);grid+='<line x1="'+L+'" y1="'+yy+'" x2="'+(W-R)+'" y2="'+yy+'" stroke="#edf1f4"/><text x="'+(L-8)+'" y="'+(yy+3)+'" text-anchor="end" fill="#9aa7b2" font-size="10">'+esc(formatter?formatter(v):fmt(v))+'</text>';}
    return '<div class="chart"><svg viewBox="0 0 '+W+' '+H+'">'+grid+'<polyline points="'+points+'" fill="none" stroke="'+(color||"#0d8b83")+'" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="'+x(valid[valid.length-1].i)+'" cy="'+y(valid[valid.length-1].v)+'" r="4" fill="'+(color||"#0d8b83")+'" stroke="#fff" stroke-width="2"/><text x="'+L+'" y="'+(H-5)+'" fill="#9aa7b2" font-size="10">'+esc(labels&&labels[0]||"")+'</text><text x="'+(W-R)+'" y="'+(H-5)+'" text-anchor="end" fill="#9aa7b2" font-size="10">'+esc(labels&&labels[labels.length-1]||"")+'</text></svg></div>';
  }
  function table(head,body,min) {
    return '<div class="table-wrap"><table style="min-width:'+(min||650)+'px"><thead><tr>'+head.map(x=>"<th>"+x+"</th>").join("")+'</tr></thead><tbody>'+(body||'<tr><td colspan="'+head.length+'" class="empty-state">暂无数据</td></tr>')+'</tbody></table></div>';
  }
  function setNav(key) {
    document.querySelectorAll(".primary-nav a,.mobile-nav a").forEach(a=>a.classList.toggle("active",a.dataset.nav===key));
    $("#breadcrumb").innerHTML='研究工作台 <span>/</span> '+({overview:"市场总览",etfs:"ETF 市场",analysis:"市场分析",backtests:"回测与组合"}[key]||"详情");
  }
  function renderOverview() {
    const last=market[market.length-1]||{}, series=market.slice(-180), top=latestEtfs.filter(x=>number(x.return_20d)!==null).sort((a,b)=>b.return_20d-a.return_20d).slice(0,8);
    const body=top.map(x=>'<tr><td><a class="code-link" href="#/etfs/'+encodeURIComponent(x.code)+'">'+esc(x.code)+'</a><div class="subtext">'+esc(x.name)+'</div></td><td>'+esc(x.index_name||"—")+'</td><td>'+p(x.return_20d)+'</td><td>'+integer(x.return_20d_rank)+'</td><td>'+pct(x.volatility_20d)+'</td><td>'+money(x.scale)+'</td></tr>').join("");
    app.innerHTML=heading("市场总览","从全市场横截面观察 ETF 收益、风险和市场状态。","最新交易日<br><strong>"+date(last.date)+"</strong>")+
      '<div class="grid kpi-grid">'+
      kpi("ETF 样本数",integer(manifest.universe.etf_count),"当前筛选 universe")+
      kpi("上涨占比 · 1D",pct(last.return_1d_advancing_ratio),integer(last.return_1d_advancers)+" 只上涨 / "+integer(last.return_1d_count)+" 只有效样本",cls(last.return_1d_advancing_ratio))+
      kpi("中位收益 · 20D",pct(last.return_20d_median),"横截面中位数",cls(last.return_20d_median))+
      kpi("中位波动 · 20D",pct(last.volatility_20d_median),"年化波动率")+'</div>'+
      '<div class="grid two-col"><section class="card section-card"><div class="section-head"><div class="section-title">市场广度 · 20 日上涨比例</div><span class="section-note">最近 180 个交易日</span></div>'+chart(series.map(x=>x.return_20d_advancing_ratio),series.map(x=>x.date),null,pct)+'</section>'+
      '<section class="card section-card"><div class="section-head"><div class="section-title">当前市场状态</div>'+pill(last.market_state)+'</div><div class="state-grid">'+
      '<div class="state-item"><span>趋势状态</span><strong>'+pill(last.trend_state)+'</strong><small>样本 '+integer(last.trend_sample_count)+'</small></div>'+
      '<div class="state-item"><span>风险状态</span><strong>'+pill(last.risk_state)+'</strong><small>有效历史 '+integer(last.risk_history_valid_count)+'</small></div>'+
      '<div class="state-item"><span>20D 中位收益</span><strong class="'+cls(last.return_20d_median)+'">'+pct(last.return_20d_median)+'</strong></div>'+
      '<div class="state-item"><span>20D 中位波动</span><strong>'+pct(last.volatility_20d_median)+'</strong></div>'+
      '<div class="state-item"><span>上涨 / 下跌</span><strong>'+integer(last.return_1d_advancers)+' / '+integer(last.return_1d_decliners)+'</strong></div>'+
      '<div class="state-item"><span>20D 日均成交额中位数</span><strong>'+money(last.amount_ma_20d_median)+'</strong></div></div>'+
      '<div class="notice">市场状态是规则化描述标签，不是预测信号；样本不足时会标记为 insufficient。</div></section></div>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">20 日动量领先 ETF</div><a class="back-link" href="#/etfs">查看全部 ETF →</a></div>'+
      table(["ETF","跟踪指数","20D 收益","全市场排名","20D 波动","规模"],body)+'</section>'+
      '<div class="notice">样本口径：当前筛选 ETF 集合，不是历史 point-in-time universe。</div>';
  }
  function renderEtfs() {
    const q=state.q.trim().toLowerCase();
    let items=manifest.etfs.filter(x=>[x.code,x.name,x.index_name,x.index_code].join(" ").toLowerCase().includes(q));
    items.sort((a,b)=>{const av=state.sort==="scale"?number(a.scale):number(a.latest&&a.latest[state.sort]),bv=state.sort==="scale"?number(b.scale):number(b.latest&&b.latest[state.sort]);if(av===null)return 1;if(bv===null)return -1;return (av-bv)*state.dir;});
    const pages=Math.max(1,Math.ceil(items.length/state.size));state.page=Math.min(state.page,pages);
    const start=(state.page-1)*state.size, page=items.slice(start,start+state.size);
    const body=page.map(x=>{const r=x.latest||{};return '<tr><td><a class="code-link" href="#/etfs/'+encodeURIComponent(x.code)+'">'+esc(x.code)+'</a><div class="subtext">'+esc(x.name)+'</div></td><td>'+esc(x.index_name||"—")+'<div class="subtext">'+esc(x.index_code||"")+'</div></td><td>'+money(x.scale)+'</td><td>'+p(r.return_1d)+'</td><td>'+p(r.return_20d)+'</td><td>'+integer(r.return_20d_rank)+'</td><td>'+pct(r.volatility_20d)+'</td><td>'+pct(r.max_drawdown_60d)+'</td><td>'+money(r.amount_ma_20d)+'</td><td>'+pct(number(r.pe_percentile)==null?null:r.pe_percentile/100)+'</td><td>'+pct(number(r.pb_percentile)==null?null:r.pb_percentile/100)+'</td><td>'+pct(number(r.ps_percentile)==null?null:r.ps_percentile/100)+'</td></tr>';}).join("");
    app.innerHTML=heading("ETF 市场","当前筛选 universe 的横截面数据。支持搜索、排序和分页。","样本 "+integer(manifest.universe.etf_count)+" 只<br>特征日期 "+date(manifest.latest_feature_date))+
      '<section class="card section-card"><div class="section-head"><div class="section-title">ETF 列表</div><div class="section-note">缺失值不参与排名</div></div>'+
      '<div class="toolbar" style="margin-bottom:14px"><input id="etf-search" class="search-input" type="search" placeholder="搜索代码、名称、指数…" value="'+esc(state.q)+'">'+
      '<select id="etf-sort" class="select-input"><option value="return_20d">按 20D 收益</option><option value="return_60d">按 60D 收益</option><option value="return_250d">按 250D 收益</option><option value="volatility_20d">按 20D 波动</option><option value="max_drawdown_60d">按 60D 回撤</option><option value="amount_ma_20d">按成交额</option><option value="pe_percentile">按 PE 分位</option><option value="pb_percentile">按 PB 分位</option><option value="ps_percentile">按 PS 分位</option><option value="scale">按规模</option></select>'+
      '<button class="btn" id="sort-dir">'+(state.dir<0?"降序 ↓":"升序 ↑")+'</button><select id="page-size" class="select-input"><option>50</option><option>100</option><option>200</option></select></div>'+
      table(["ETF","跟踪指数","规模","1D 收益","20D 收益","20D 全市场排名","20D 波动","60D 最大回撤","20D 日均成交额","PE 分位","PB 分位","PS 分位"],body,1120)+
      '<div class="pagination"><span>显示 '+(items.length?start+1:0)+'–'+Math.min(start+state.size,items.length)+' 条，共 '+integer(items.length)+' 条</span><div class="pagination-controls"><button class="btn" id="prev" '+(state.page<=1?"disabled":"")+'>上一页</button><span class="btn">'+state.page+' / '+pages+'</span><button class="btn" id="next" '+(state.page>=pages?"disabled":"")+'>下一页</button></div></div></section>'+
      '<div class="notice">排名按当前筛选 universe 的全市场横截面计算，不是同类排名；当前 ETF 成员集合并非历史 point-in-time 成分。</div>';
    $("#etf-search").addEventListener("input",e=>{state.q=e.target.value;state.page=1;renderEtfs();});
    $("#etf-sort").value=state.sort;
    $("#etf-sort").addEventListener("change",e=>{state.sort=e.target.value;state.page=1;renderEtfs();});
    $("#sort-dir").addEventListener("click",()=>{state.dir*=-1;renderEtfs();});
    $("#page-size").value=String(state.size);
    $("#page-size").addEventListener("change",e=>{state.size=Number(e.target.value);state.page=1;renderEtfs();});
    $("#prev").addEventListener("click",()=>{state.page--;renderEtfs();});
    $("#next").addEventListener("click",()=>{state.page++;renderEtfs();});
  }
  async function renderDetail(code) {
    const item=manifest.etfs.find(x=>x.code===code);
    if(!item){app.innerHTML='<div class="error-state">找不到 ETF：'+esc(code)+'<p><a class="back-link" href="#/etfs">返回列表</a></p></div>';return;}
    app.innerHTML='<div class="loading-state"><div class="loader"></div><p>正在载入 '+esc(code)+' 的历史数据…</p></div>';
    const files=await Promise.all([get(item.kline_path),get(item.feature_path),item.valuation_paths.PE?get(item.valuation_paths.PE):null,item.valuation_paths.PB?get(item.valuation_paths.PB):null,item.valuation_paths.PS?get(item.valuation_paths.PS):null]);
    const kl=rows(files[0]), ft=rows(files[1]), latest=item.latest||{};
    const valuations={PE:files[2]?rows(files[2]):[],PB:files[3]?rows(files[3]):[],PS:files[4]?rows(files[4]):[]};
    const val=Object.keys(valuations).map(k=>{const a=valuations[k],z=a[a.length-1];return '<div class="state-item"><span>'+k+' 估值</span><strong>'+(z?fmt(z.value,3):"—")+'</strong><small>历史分位 '+(z?pct(z.historical_percentile/100):"—")+'</small></div>';}).join("");
    const fields=[["1 日收益","return_1d"],["5 日收益","return_5d"],["20 日收益","return_20d"],["60 日收益","return_60d"],["120 日收益","return_120d"],["250 日收益","return_250d"],["20 日波动","volatility_20d"],["60 日波动","volatility_60d"],["250 日波动","volatility_250d"],["20 日最大回撤","max_drawdown_20d"],["60 日最大回撤","max_drawdown_60d"],["250 日最大回撤","max_drawdown_250d"],["20 日成交额均值","amount_ma_20d"],["PE 历史分位","pe_percentile"],["PB 历史分位","pb_percentile"],["PS 历史分位","ps_percentile"]];
    const metrics=fields.map(a=>metric(a[0],a[1].includes("amount")?money(latest[a[1]]):a[1].includes("percentile")?pct(number(latest[a[1]])==null?null:latest[a[1]]/100):pct(latest[a[1]]))).join("");
    app.innerHTML=heading(item.name||code,code+" · "+(item.index_name||"指数未标注")+" · "+(item.index_code||""),'<a class="back-link" href="#/etfs">← 返回 ETF 列表</a><br>数据日期 '+date(latest.feature_date))+
      '<div class="grid kpi-grid">'+kpi("20D 收益",pct(latest.return_20d),"全市场排名 "+integer(latest.return_20d_rank),cls(latest.return_20d))+kpi("60D 收益",pct(latest.return_60d),"全市场排名 "+integer(latest.return_60d_rank),cls(latest.return_60d))+kpi("20D 波动",pct(latest.volatility_20d),"60D 波动 "+pct(latest.volatility_60d))+kpi("规模",money(item.scale),"20D 日均成交额 "+money(latest.amount_ma_20d))+'</div>'+
      '<section class="card section-card"><div class="section-head"><div class="section-title">历史区间</div><select id="detail-range" class="select-input"><option value="60">最近 60 日</option><option value="120">最近 120 日</option><option value="250" selected>最近 250 日</option><option value="500">最近 500 日</option><option value="1000">最近 1000 日</option><option value="all">全部历史</option></select></div><div class="subtext">详情文件按 ETF 按需加载；区间切换只更新本地已加载序列。</div></section>'+
      '<div class="grid two-col" style="margin-top:15px"><section class="card section-card"><div class="section-head"><div class="section-title">前复权收盘价</div><span class="section-note">价格序列</span></div><div id="detail-price-chart"></div></section>'+
      '<section class="card section-card"><div class="section-head"><div class="section-title">20 日收益率</div><span class="section-note">历史特征序列</span></div><div id="detail-return-chart"></div></section></div>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">成交额</div><span class="section-note">日成交额历史</span></div><div id="detail-amount-chart"></div></section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">最新特征快照</div><span class="section-note">'+date(latest.feature_date)+'</span></div><div class="metric-list">'+metrics+'</div></section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">跟踪指数估值</div><span class="section-note">'+esc(item.index_name||"")+' · '+esc(item.index_code||"")+'</span></div><div class="state-grid">'+val+'</div><div class="subtext" style="margin-top:12px">估值按跟踪指数关联；ETF 自身历史溢价率等无数据项不作推算。</div></section>';
    const updateCharts=()=>{
      const value=$("#detail-range").value, count=value==="all"?kl.length:Number(value);
      const k=kl.slice(-count), f=ft.slice(-count), labels=[k[0]&&k[0].date,k[k.length-1]&&k[k.length-1].date];
      $("#detail-price-chart").innerHTML=chart(k.map(x=>x.close),labels);
      $("#detail-return-chart").innerHTML=chart(f.map(x=>x.return_20d),[f[0]&&f[0].date,f[f.length-1]&&f[f.length-1].date],null,pct);
      $("#detail-amount-chart").innerHTML=chart(k.map(x=>x.amount),labels,"#4778a8",money);
    };
    $("#detail-range").addEventListener("change",updateCharts);
    updateCharts();
  }
  function renderAnalysis() {
    if(!analysisEnd && market.length) analysisEnd=market[market.length-1].date;
    if(!analysisStart && market.length) analysisStart=market[Math.max(0,market.length-250)].date;
    const series=market.filter(x=>(!analysisStart||x.date>=analysisStart)&&(!analysisEnd||x.date<=analysisEnd)), last=series[series.length-1]||{}, labels=series.map(x=>x.date), counts={};
    series.forEach(x=>counts[x.market_state||"unknown"]=(counts[x.market_state||"unknown"]||0)+1);
    const states=Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(x=>'<div class="state-item"><span>市场状态</span><strong>'+pill(x[0])+'</strong><small>'+x[1]+' 个交易日</small></div>').join("");
    const valuationRows=indexValuations.filter(x=>x.valuation_level==="tracking_index").sort((a,b)=>(number(b.pe_percentile)||-1)-(number(a.pe_percentile)||-1)).slice(0,30).map(x=>'<tr><td>'+esc(x.index_name)+'</td><td>'+esc(x.index_code)+'</td><td>'+date(x.feature_date)+'</td><td>'+fmt(x.pe_value,2)+'</td><td>'+pct(x.pe_percentile/100)+'</td><td>'+fmt(x.pb_value,2)+'</td><td>'+pct(x.pb_percentile/100)+'</td><td>'+fmt(x.ps_value,2)+'</td><td>'+pct(x.ps_percentile/100)+'</td></tr>').join("");
    const body=series.slice(-30).reverse().map(x=>'<tr><td>'+date(x.date)+'</td><td>'+pill(x.trend_state)+'</td><td>'+pill(x.risk_state)+'</td><td>'+pill(x.market_state)+'</td><td>'+p(x.return_1d_median)+'</td><td>'+p(x.return_20d_median)+'</td><td>'+pct(x.return_20d_advancing_ratio)+'</td><td>'+pct(x.volatility_20d_median)+'</td></tr>').join("");
    app.innerHTML=heading("市场分析","按交易日观察市场广度、横截面收益、波动和规则化状态变化。","最近日期<br><strong>"+date(last.date)+"</strong>")+
      '<section class="card section-card" style="margin-bottom:15px"><div class="toolbar"><label class="section-note">开始日期 <input class="select-input" type="date" id="analysis-start" value="'+esc(analysisStart)+'"></label><label class="section-note">结束日期 <input class="select-input" type="date" id="analysis-end" value="'+esc(analysisEnd)+'"></label><button class="btn" id="analysis-reset">最近 250 日</button></div></section>'+
      '<div class="grid kpi-grid">'+kpi("20D 上涨比例",pct(last.return_20d_advancing_ratio),"当前市场广度")+kpi("20D 中位收益",pct(last.return_20d_median),"全市场横截面",cls(last.return_20d_median))+kpi("20D 波动中位数",pct(last.volatility_20d_median),"横截面风险")+kpi("60D 回撤中位数",pct(last.max_drawdown_60d_median),"横截面回撤")+'</div>'+
      '<div class="grid two-col"><section class="card section-card"><div class="section-head"><div class="section-title">20D 中位收益</div><span class="section-note">最近 250 个交易日</span></div>'+chart(series.map(x=>x.return_20d_median),labels,null,pct)+'</section><section class="card section-card"><div class="section-head"><div class="section-title">20D 上涨比例</div><span class="section-note">横截面上涨家数占比</span></div>'+chart(series.map(x=>x.return_20d_advancing_ratio),labels)+'</section></div>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">市场状态分布</div><span class="section-note">最近 250 个交易日</span></div><div class="state-grid">'+states+'</div></section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">最近 30 个交易日</div><span class="section-note">按日期倒序</span></div>'+table(["日期","趋势","风险","综合状态","1D 中位收益","20D 中位收益","20D 上涨比例","20D 波动中位数"],body,900)+'</section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">跟踪指数估值快照</div><span class="section-note">最新可用日期 · 指数 PE/PB/PS</span></div>'+table(["指数","代码","日期","PE","PE 分位","PB","PB 分位","PS","PS 分位"],valuationRows,900)+'</section>'+
      '<div class="notice">状态标签是描述性规则结果，不是预测；完整判定依据见 data/analysis/market/daily.json。</div>';
    $("#analysis-start").addEventListener("change",e=>{analysisStart=e.target.value;renderAnalysis();});
    $("#analysis-end").addEventListener("change",e=>{analysisEnd=e.target.value;renderAnalysis();});
    $("#analysis-reset").addEventListener("click",()=>{analysisEnd=market[market.length-1].date;analysisStart=market[Math.max(0,market.length-250)].date;renderAnalysis();});
  }
  async function renderBacktests() {
    const runs=manifest.backtests.slice().sort((a,b)=>String(b.end_date).localeCompare(String(a.end_date)));
    let scenarios=[], periods=[];
    try{scenarios=rows(await get("portfolio/scenarios.json"));}catch(e){}
    try{periods=rows(await get("portfolio/periods.json"));}catch(e){}
    const portfolio=scenarios.map(x=>'<tr><td>'+esc(x.scenario_id)+'</td><td>'+esc(x.weighting)+'</td><td>'+esc(x.cost_profile||"base")+'</td><td>'+pct(x.volatility_target_annualized)+'</td><td>'+pct(x.total_return)+'</td><td>'+pct(x.annualized_volatility)+'</td><td>'+pct(x.max_drawdown)+'</td><td>'+fmt(x.sharpe,3)+'</td></tr>').join("");
    const oos=periods.filter(x=>x.period==="out_of_sample").map(x=>'<tr><td>'+esc(x.scenario_id)+'</td><td>'+pct(x.total_return)+'</td><td>'+pct(x.annualized_volatility)+'</td><td>'+pct(x.max_drawdown)+'</td><td>'+fmt(x.sharpe,3)+'</td><td>'+pct(x.benchmark_total_return)+'</td></tr>').join("");
    const compareBody=runs.map(x=>'<tr><td><a class="code-link" href="#/backtests/'+encodeURIComponent(x.run_id)+'">'+esc(x.run_id)+'</a></td><td>'+p(x.total_return)+'</td><td>'+pct(x.annualized_return)+'</td><td>'+pct(x.annualized_volatility)+'</td><td>'+fmt(x.sharpe,3)+'</td><td>'+pct(x.max_drawdown)+'</td><td>'+pct(x.benchmark_total_return)+'</td><td>'+money(x.total_cost)+'</td></tr>').join("");
    const cards=runs.map(x=>'<a class="card run-card" href="#/backtests/'+encodeURIComponent(x.run_id)+'"><h3>'+esc(x.strategy_name||x.run_id)+'</h3><div class="run-meta">'+esc(x.run_id)+'<br>'+date(x.start_date)+' — '+date(x.end_date)+'</div><div class="run-metrics"><div><strong class="'+cls(x.total_return)+'">'+pct(x.total_return)+'</strong><span>累计收益</span></div><div><strong>'+fmt(x.sharpe,3)+'</strong><span>Sharpe</span></div><div><strong class="negative">'+pct(x.max_drawdown)+'</strong><span>最大回撤</span></div></div></a>').join("");
    app.innerHTML=heading("回测与组合","查看策略净值、交易记录、持仓归因，以及组合权重和风险控制实验。","回测运行数<br><strong>"+integer(runs.length)+"</strong>")+
      '<section class="card section-card"><div class="section-head"><div class="section-title">回测运行</div><span class="section-note">点击进入详情</span></div><div class="grid three-col">'+cards+'</div></section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">回测横向对比</div><span class="section-note">统一指标口径</span></div>'+table(["实验","累计收益","年化收益","年化波动","Sharpe","最大回撤","基准收益","交易成本"],compareBody,900)+'</section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">组合实验摘要</div><span class="section-note">阶段 7 · 探索性结果</span></div>'+table(["组合","权重","成本档","波动目标","累计收益","年化波动","最大回撤","Sharpe"],portfolio,900)+'</section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">时间留出诊断期</div><span class="section-note">2023–2026 · 非独立盲测</span></div>'+table(["组合","累计收益","年化波动","最大回撤","Sharpe","同期基准"],oos,800)+'<div class="notice">时间留出期此前已参与全历史探索，不能视为完全独立的样本外验证。底层动量信号未通过阶段 6 验收，组合结果仍属探索性。</div></section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="tag-row"><a class="btn" href="https://github.com/xuxiaozhou03/quant/blob/main/docs/robustness-report.md" target="_blank" rel="noreferrer">稳健性报告 ↗</a><a class="btn" href="https://github.com/xuxiaozhou03/quant/blob/main/docs/portfolio-report.md" target="_blank" rel="noreferrer">组合研究报告 ↗</a></div></section>';
  }
  async function renderRun(id) {
    const run=manifest.backtests.find(x=>x.run_id===id);
    if(!run){app.innerHTML='<div class="error-state">找不到回测运行：'+esc(id)+'<p><a class="back-link" href="#/backtests">返回</a></p></div>';return;}
    app.innerHTML='<div class="loading-state"><div class="loader"></div><p>正在载入回测详情…</p></div>';
    const files=await Promise.all([get(run.summary_path),get(run.daily_path),get(run.trades_path),get(run.holdings_path),get(run.config_path)]);
    const summary=Object.fromEntries(files[0].fields.map((k,i)=>[k,files[0].data[0][i]])), daily=rows(files[1]), trades=rows(files[2]), holdings=rows(files[3]), config=files[4];
    const last=daily[daily.length-1], current=holdings.filter(x=>x.date===last.date).sort((a,b)=>b.weight-a.weight);
    const tradeBody=trades.slice(-30).reverse().map(x=>'<tr><td>'+date(x.date)+'</td><td>'+esc(x.code)+'</td><td>'+(x.side==="buy"?"买入":"卖出")+'</td><td>'+integer(x.quantity)+'</td><td>'+fmt(x.fill_price,3)+'</td><td>'+money(x.fill_notional)+'</td><td>'+money(x.commission+x.slippage_cost)+'</td></tr>').join("");
    const holdBody=current.map(x=>'<tr><td>'+esc(x.code)+'</td><td>'+integer(x.units)+'</td><td>'+fmt(x.mark_price,3)+'</td><td>'+money(x.market_value)+'</td><td>'+pct(x.weight)+'</td><td>'+(x.stale?"是":"否")+'</td></tr>').join("");
    const labels=daily.map(x=>x.date), yearly={};
    daily.forEach(x=>{const y=String(x.date).slice(0,4);(yearly[y]||(yearly[y]=[])).push(number(x.daily_return)||0);});
    const annualBody=Object.entries(yearly).sort((a,b)=>a[0].localeCompare(b[0])).map(([year,rs])=>{
      const total=rs.reduce((a,b)=>a*(1+b),1)-1, avg=rs.reduce((a,b)=>a+b,0)/rs.length;
      const variance=rs.length>1?rs.reduce((a,b)=>a+(b-avg)*(b-avg),0)/(rs.length-1):0, vol=Math.sqrt(variance*252);
      let nav=1,peak=1,dd=0;rs.forEach(v=>{nav*=1+v;peak=Math.max(peak,nav);dd=Math.min(dd,nav/peak-1);});
      return '<tr><td>'+year+'</td><td>'+p(total)+'</td><td>'+pct(vol)+'</td><td>'+pct(dd)+'</td><td>'+rs.length+'</td></tr>';
    }).join("");
    const strategy=config.strategy||{}, costs=config.costs||{}, controls=config.risk_controls||{};
    const assumptions=[
      ["权重方式",strategy.weighting||"—"],["持仓数量",integer(strategy.holdings_count)],["调仓频率",strategy.rebalance_frequency||"—"],
      ["单只目标权重上限",pct(strategy.max_position_weight)],["年化波动目标",pct(strategy.volatility_target_annualized)],
      ["单次调仓换手上限",pct(strategy.max_turnover_per_rebalance)],["单边佣金",pct(costs.commission_rate_per_side)],
      ["单边滑点",pct(costs.slippage_rate_per_side)],["最大组合敞口",pct(controls.max_gross_exposure)]
    ].map(x=>metric(x[0],esc(x[1]))).join("");
    app.innerHTML=heading(summary.strategy_name||id,id+" · "+date(summary.start_date)+" 至 "+date(summary.end_date),'<a class="back-link" href="#/backtests">← 返回回测列表</a>')+
      '<div class="grid kpi-grid">'+kpi("累计收益",pct(summary.total_return),"复利净值",cls(summary.total_return))+kpi("年化收益",pct(summary.annualized_return),"")+kpi("Sharpe",fmt(summary.sharpe,3),"风险调整收益")+kpi("最大回撤",pct(summary.max_drawdown),"峰值到谷值","negative")+'</div>'+
      '<div class="grid two-col"><section class="card section-card"><div class="section-head"><div class="section-title">策略净值</div><span class="section-note">基准 '+pct(summary.benchmark_total_return)+'</span></div>'+chart(daily.map(x=>x.nav),labels)+'</section><section class="card section-card"><div class="section-head"><div class="section-title">回撤曲线</div><span class="section-note">最大回撤 '+pct(summary.max_drawdown)+'</span></div>'+chart(daily.map(x=>x.drawdown),labels,"#c45b58",pct)+'</section></div>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">策略参数与成本假设</div></div><div class="metric-list">'+assumptions+'</div></section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">年度表现</div><span class="section-note">按自然年汇总日收益</span></div>'+table(["年份","年度收益","年化波动","年内最大回撤","交易日数"],annualBody,650)+'</section>'+
      '<section class="card section-card" style="margin-top:15px"><div class="section-head"><div class="section-title">组合风险与执行</div></div><div class="metric-list">'+
      metric("年化波动",pct(summary.annualized_volatility))+metric("累计换手",fmt(summary.total_turnover))+metric("交易次数",integer(summary.total_trades))+metric("总交易成本",money(summary.total_cost))+metric("平均总敞口",pct(summary.average_gross_exposure))+metric("平均现金权重",pct(summary.average_cash_weight))+metric("平均 HHI",fmt(summary.average_hhi,3))+metric("平均前三大权重",pct(summary.average_top3_weight))+metric("平均持仓数",fmt(summary.average_holding_count,1))+'</div></section>'+
      '<div class="grid two-col" style="margin-top:15px"><section class="card section-card"><div class="section-head"><div class="section-title">最新持仓</div><span class="section-note">'+date(last.date)+'</span></div>'+table(["ETF","份额","收盘价","市值","组合权重","价格陈旧"],holdBody,650)+'</section><section class="card section-card"><div class="section-head"><div class="section-title">最近 30 笔交易</div><span class="section-note">按时间倒序</span></div>'+table(["日期","ETF","方向","数量","成交价","成交额","成本"],tradeBody,680)+'</section></div>'+
      '<div class="notice">该回测使用当前筛选 ETF universe，不是历史 point-in-time 成分；基准为描述性等权组合，未计入基准交易成本。回测结果不代表未来表现。</div>';
  }
  async function render() {
    const parts=decodeURIComponent(location.hash||"#/").replace(/^#\/?/,"").split("/").filter(Boolean);
    try {
      if(!manifest){
        app.innerHTML='<div class="loading-state"><div class="loader"></div><p>正在载入数据清单…</p></div>';
        manifest=await get("manifest.json");
        const pair=await Promise.all([get(manifest.datasets.etf_latest),get(manifest.datasets.market_daily),get(manifest.datasets.index_valuation_latest)]);
        latestEtfs=rows(pair[0]);market=rows(pair[1]);indexValuations=rows(pair[2]);
        $("#version-chip").textContent="DATA "+String(manifest.data_version).slice(0,7);
        const provenancePath=manifest.datasets&&manifest.datasets.provenance_index;
        if(provenancePath){
          const provenanceUrl=new URL(provenancePath,root).href;
          const provenanceLink=$("#provenance-link"),footerLink=$("#provenance-footer-link");
          provenanceLink.href=provenanceUrl;provenanceLink.hidden=false;
          footerLink.href=provenanceUrl;footerLink.hidden=false;
        }
        $("#data-status-text").textContent=manifest.universe.etf_count+" ETFs · "+date(manifest.latest_feature_date);
      }
      if(!parts.length){setNav("overview");renderOverview();}
      else if(parts[0]==="etfs"&&parts[1]){setNav("etfs");await renderDetail(parts[1]);}
      else if(parts[0]==="etfs"){setNav("etfs");renderEtfs();}
      else if(parts[0]==="analysis"){setNav("analysis");renderAnalysis();}
      else if(parts[0]==="backtests"&&parts[1]){setNav("backtests");await renderRun(parts[1]);}
      else if(parts[0]==="backtests"){setNav("backtests");await renderBacktests();}
      else{setNav("overview");renderOverview();}
    } catch(error) {
      app.innerHTML='<div class="error-state"><h2>数据暂时无法加载</h2><p>'+esc(error.message)+'</p><p>请稍后刷新，或检查 GitHub Pages 部署的数据版本。</p></div>';
      $("#data-status-text").textContent="数据加载失败";
    }
  }
  window.addEventListener("hashchange",render);
  render();
})();
