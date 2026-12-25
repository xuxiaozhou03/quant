# 开源量化项目收集

> 收集开源量化交易、投研、回测、数据和 AI 金融项目，作为本仓库的项目索引。
>
> 说明：项目功能根据其公开定位归纳；具体市场支持、交易接口、许可证、维护状态及数据费用，请以各项目仓库文档为准。开源框架不代表行情数据或实盘交易权限免费。

## 1. 综合量化交易平台

| 项目 | 地址 | 核心功能 |
|---|---|---|
| VeighNa (vn.py) | https://github.com/vnpy/vnpy | Python量化交易框架；策略开发、CTA回测、行情/交易接口及风险管理，面向国内期货及多类市场生态 |
| QUANTAXIS | https://github.com/yutiansut/QUANTAXIS | 量化投研与交易框架；金融数据管理、策略回测、交易执行及分析 |
| WonderTrader | https://github.com/wondertrader/wondertrader | C++量化交易框架；行情接入、策略引擎、回测和实盘交易 |
| Hikyuu | https://github.com/fasiondog/hikyuu | 量化投资研究库；技术指标、交易系统、资金管理和策略回测 |
| RQAlpha | https://github.com/ricequant/rqalpha | Python事件驱动回测引擎；策略研究、历史回测及风险分析 |

## 2. AI量化与机器学习

| 项目 | 地址 | 核心功能 |
|---|---|---|
| Microsoft Qlib | https://github.com/microsoft/qlib | AI量化投研平台；数据处理、因子研究、机器学习建模、策略回测和组合分析 |
| FinRL | https://github.com/AI4Finance-Foundation/FinRL | 金融强化学习框架；交易环境、强化学习算法及策略训练评估 |
| RD-Agent | https://github.com/microsoft/RD-Agent | AI驱动的研发自动化；辅助因子挖掘、研究假设生成、实验和迭代 |
| TensorTrade | https://github.com/tensortrade-org/tensortrade | 强化学习交易框架；交易环境、智能代理和奖励函数 |
| FinGPT | https://github.com/AI4Finance-Foundation/FinGPT | 开源金融大模型项目；金融文本理解、情绪分析和金融 NLP 研究 |

## 3. 回测与策略研究

| 项目 | 地址 | 核心功能 |
|---|---|---|
| Backtrader | https://github.com/mementum/backtrader | Python事件驱动回测；多周期数据、技术指标、策略开发和组合回测 |
| VectorBT | https://github.com/polakowo/vectorbt | 向量化量化分析与回测；批量策略测试、参数扫描和组合分析 |
| Zipline Reloaded | https://github.com/stefan-jansen/zipline-reloaded | Python事件驱动回测；历史数据处理、股票策略回测和绩效分析 |
| LEAN | https://github.com/QuantConnect/Lean | 多资产算法交易引擎；研究、回测和实盘交易基础设施 |
| bt | https://github.com/pmorissette/bt | 资产配置与组合回测；组合构建、再平衡和绩效分析 |
| PyBroker | https://github.com/edtechre/pybroker | Python策略回测；机器学习集成、事件驱动策略和策略评估 |
| QF-Lib | https://github.com/quarkfin/qf-lib | 量化金融研究工具；回测、风险分析和投资组合管理 |

## 4. 数字资产量化交易

| 项目 | 地址 | 核心功能 |
|---|---|---|
| Freqtrade | https://github.com/freqtrade/freqtrade | 加密资产交易机器人；策略回测、参数优化、机器学习扩展和实盘执行 |
| Hummingbot | https://github.com/hummingbot/hummingbot | 加密资产做市与套利框架；连接中心化/去中心化交易场所 |
| Jesse | https://github.com/jesse-ai/jesse | 加密资产量化框架；策略开发、回测、优化和实盘交易 |
| NautilusTrader | https://github.com/nautechsystems/nautilus_trader | Rust/Python事件驱动交易系统；多资产、多交易场所回测与实盘执行 |
| CCXT | https://github.com/ccxt/ccxt | 统一加密货币交易所 API；行情、市场信息、账户和订单接口 |

## 5. 行情数据与基础设施

| 项目 | 地址 | 核心功能 |
|---|---|---|
| Tushare | https://github.com/waditu/tushare | 中国金融数据接口；股票、指数、基金、期货及财务数据（部分数据需权限/积分） |
| AKShare | https://github.com/akfamily/akshare | 开源金融数据接口；A股、港股、美股、期货、基金、宏观及另类数据 |
| TA-Lib Python | https://github.com/TA-Lib/ta-lib-python | 技术分析指标接口；均线、MACD、RSI、布林带等指标计算 |
| Polars | https://github.com/pola-rs/polars | 高性能 DataFrame；行情数据清洗、转换、聚合和特征工程 |

## 6. 自动化交易与其他工具

| 项目 | 地址 | 核心功能 |
|---|---|---|
| EasyTrader | https://github.com/shidenggui/easytrader | 国内证券客户端自动化交易接口；账户操作和订单执行，需核实券商及客户端兼容性 |
| ABu | https://github.com/bbfamily/abu | 量化交易研究工具；市场数据、策略回测、选股和机器学习相关功能 |

## 7. 按用途选型

| 目标 | 可优先研究的项目 | 关注点 |
|---|---|---|
| AI量化投研 | Qlib、RD-Agent、FinRL | 因子研究、机器学习、强化学习 |
| 国内股票/期货交易 | VeighNa、WonderTrader、Hikyuu | 行情与券商/期货公司接口、策略执行 |
| 策略快速回测 | Backtrader、VectorBT、LEAN | 回测模型、手续费、滑点和数据质量 |
| 加密资产自动交易 | Freqtrade、Jesse、CCXT | 交易所适配、订单管理和风控 |
| 做市与套利 | Hummingbot | 流动性、库存管理、交易成本 |
| 金融数据采集 | AKShare、Tushare | 数据覆盖、授权、稳定性和更新频率 |
| 组合配置 | bt、Qlib | 资产配置、再平衡和风险评估 |

## 8. 后续维护字段

建议后续逐项补充以下信息，避免只按 Star 数量判断项目价值：

- GitHub Stars / Forks
- 最近提交时间、Release 时间及 Issue 活跃度
- License（开源许可证）
- 主要语言、运行环境和依赖
- 支持市场与交易所/券商接口
- 数据源、数据授权及费用
- 回测能力、实盘能力和风控机制
- 文档质量、示例策略和部署难度
- 是否适合生产环境，以及已知限制

## 9. 延伸资源

- Awesome Systematic Trading: https://github.com/MarkRaffan/awesome-systematic-trading
- Awesome AI for Finance: https://github.com/AI4Finance-Foundation/Awesome-AI4Finance

---

*本清单为持续收集文档。项目收录不构成投资建议，也不代表对项目安全性、收益能力或生产可用性的背书。*
