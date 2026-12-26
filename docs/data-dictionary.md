# 数据字典与目录说明

本文说明仓库中研究数据的主要路径、粒度和格式。具体字段定义以对应脚本中的字段列表、definitions 文件和 schema 为准；紧凑数据集统一采用 fields + data 行数组，行内位置由 fields 顺序决定。

## 1. 原始采集数据

| 路径 | 粒度 | 结构/用途 |
|---|---|---|
| data/etf/list.json | 当前 ETF universe | fields: code、name、scale、index_name、index_code、premium_rate_pct；data 为紧凑行数组 |
| data/klines/{ETF_CODE}.json | ETF × 交易日 | code、adjustment、fields、data；前复权日 K |
| data/valuation/{INDEX_CODE}/{PE|PB|PS}.json | 跟踪指数 × 交易日 × 估值类型 | index_code、valuation_type、fields: date/value/historical_percentile、data |
| data/status.json | 采集任务 | 各 ETF K 线/指数估值任务的状态、尝试次数、重试时间、错误和最近成功日期 |

采集数据质量规则见 scripts/data_validation.py。ETF universe 采用当前筛选口径，不是全部上市 ETF；K 线和估值历史按来源可用范围保存。

## 2. 特征数据

| 路径 | 粒度 | 内容 |
|---|---|---|
| data/features/etf/{ETF_CODE}.json | ETF × 交易日 | 收益、价格位置、波动/回撤、成交额/成交量及同日横截面排名 |
| data/features/index/{INDEX_CODE}.json | 指数 × 交易日 | PE/PB/PS 当前值、历史分位、变化和 Z-score |
| data/features/metadata/feature_definitions.json | 特征版本 | 纵向/横截面定义、窗口、排名规则和数据限制 |

完整定义见 docs/feature-engineering.md。横截面排名在当前筛选 universe 内按交易日计算；历史排名不代表 point-in-time 成分排名。

## 3. 分析与研究数据

| 路径 | 粒度 | 内容 |
|---|---|---|
| data/analysis/market/daily.json | 交易日 | 市场广度、收益分布、风险分布和规则化市场状态 |
| data/analysis/etf/latest.json | ETF × 最新共同特征日 | 多周期收益/排名、强弱持续性和风险快照 |
| data/analysis/index/valuation_latest.json | 跟踪指数 | PE/PB/PS 最新值、历史分位和代表 ETF 历史关联 |
| data/analysis/metadata/analysis_definitions.json | 分析版本 | 阈值、样本要求、缺失处理和 universe 限制 |
| data/research/signal_study/summary.json | 信号假设/观察期 | 探索性信号与前瞻收益初筛 |
| data/research/signal_study/market_states.json | 信号 × 市场状态 | 条件收益和样本诊断 |
| data/research/signal_study/risk_filters.json | 风险过滤条件 | 风险过滤初筛结果 |
| data/research/signal_study/definitions.json | 研究版本 | 信号时间、前瞻窗口、限制和研究状态 |

市场分析定义见 docs/market-analysis.md；信号研究协议见 docs/strategy-research.md。信号初筛不是已验证策略。

## 4. 回测与组合结果

| 路径 | 粒度 | 内容 |
|---|---|---|
| data/backtests/{RUN_ID}/summary.json | 单次实验 | 主要绩效指标、完整配置快照和 universe |
| data/backtests/{RUN_ID}/daily.json | 实验 × 交易日 | 资金、净值、收益、基准、回撤、持仓数、敞口、换手和成本 |
| data/backtests/{RUN_ID}/trades.json | 实验 × 成交 | 信号日期、执行日期、ETF、方向、数量、成交价、费用和原因 |
| data/backtests/{RUN_ID}/holdings.json | 实验 × ETF × 日期 | 份额、标记价格、市值、组合权重和 stale 标记 |
| data/backtests/{RUN_ID}/config.json | 单次实验 | 完整参数快照 |
| data/robustness/scenarios.json | 参数/成本场景 | 样本区间和场景绩效诊断 |
| data/robustness/periods.json | 场景 × 时间切分 | 样本内、验证、时间留出分段 |
| data/robustness/rolling_windows.json | 场景 × 滚动窗口 | 滚动窗口收益和风险诊断 |
| data/robustness/definitions.json | 稳健性版本 | 参数、切分和限制 |
| data/portfolio/scenarios.json | 组合场景 | 权重/风险控制方案的组合指标 |
| data/portfolio/correlations.json | 组合 × 调仓观察 | 相关性和持仓分散度诊断 |
| data/portfolio/periods.json | 组合 × 时间切分 | 分段收益与风险 |
| data/portfolio/definitions.json | 组合研究版本 | 组合配置和研究限制 |

回测、稳健性和组合研究的口径分别见 docs/backtesting.md、docs/robustness.md、docs/portfolio-research.md。当前月度动量基线未通过策略有效性验收；组合实验主要用于研究组合机制。

## 5. 版本与发布数据

| 路径 | 内容 |
|---|---|
| data/provenance/{STAGE}.json | 阶段源 commit、data_version、配置 SHA-256、输入/输出路径指纹和 workflow run |
| web/data/provenance/index.json | Pages 构建时生成的阶段 provenance 索引 |
| web/data/manifest.json | Pages 静态数据清单、数据版本、生成时间、ETF universe、回测索引和静态资源路径 |

web/data/provenance/index.json 和 web/data/ 由构建脚本生成，不作为原始采集输入。在线面板通过 manifest 中的 provenance_index 提供“版本追溯”入口。

## 6. 通用格式约定

- 日期统一为 YYYY-MM-DD 字符串。
- 紧凑 JSON：fields 定义列顺序，data 中每行必须与 fields 等长。
- 缺失数值使用 JSON null；不将缺失值伪装成 0。
- 价格、成交量、成交额、收益率和估值分位按各自定义保存；百分比显示转换规则见对应文档。
- schema_version 或定义文件中的 version 用于标识结构/口径版本；source_commit 和配置哈希用于追溯代码与参数。
