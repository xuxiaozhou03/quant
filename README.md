# Quant ETF Research

面向 A 股场内 ETF 的可复现数据研究与历史回测项目，覆盖数据采集、特征工程、市场分析、策略假设、回测、稳健性诊断、组合研究和静态 Web 展示。

<https://xuxiaozhou03.github.io/quant/>

## 项目范围

- ETF 列表、前复权日 K、指数 PE/PB/PS 数据采集。
- 按交易日期组织的纵向特征与当前筛选 universe 的横截面排名。
- 市场广度、市场状态、ETF 强弱/风险和指数估值分析。
- 可证伪的信号研究、历史回测、交易成本、稳健性与组合风险研究。
- GitHub Pages 纯静态研究面板；不包含后端、数据库、实盘交易或自动下单。

## 快速入口

- [在线研究面板](https://xuxiaozhou03.github.io/quant/)
- [完整阶段计划与验收标准](TASK.md)
- [当前执行状态](STATUS.md)
- [Agent 执行规则](AGENTS.md)
- [端到端工作流与复现指南](docs/research-workflow.md)
- [数据字典与目录说明](docs/data-dictionary.md)
- [已知限制与维护清单](docs/maintenance.md)
- [项目最终交付报告](docs/project-final-report.md)
- [静态 Web 面板说明](docs/web-dashboard.md)
- [移动端产品改版说明](docs/mobile-product-design.md)

## 本地执行

默认只打印流水线计划：

~~~bash
python scripts/run_pipeline.py
~~~

执行特征、分析、研究、回测和 Pages 数据准备：

~~~bash
python scripts/run_pipeline.py --from-stage features --to-stage web --execute
~~~

从头执行（包含联网采集）：

~~~bash
python scripts/run_pipeline.py --from-stage collection --to-stage web --execute
~~~

统一入口不会自动提交 Git；每个阶段通过校验后，再按仓库 Git 流程提交。数据采集是全有或全无事务：只有全部任务成功并完成最终校验才会整体提交数据，失败时不会提交本轮部分成功数据。

## 研究报告

- [特征工程定义](docs/feature-engineering.md)
- [市场分析报告](docs/market-analysis-report.md)
- [策略研究报告](docs/strategy-research-report.md)
- [回测报告](docs/backtest-report.md)
- [稳健性诊断报告](docs/robustness-report.md)
- [组合研究报告](docs/portfolio-report.md)

## 数据口径与限制

- ETF universe 是当前筛选后的代表性集合，不代表全部上市 ETF。
- 历史排名使用当前成员集合，不是 point-in-time 历史成分。
- 历史规模、历史溢价率和指数日 K 不可用时，不推算相关指标。
- 回测和组合结果为研究诊断，不构成未来收益保证；当前月度动量基线未通过策略有效性验收。
