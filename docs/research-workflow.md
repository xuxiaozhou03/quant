# 研究工作流与复现指南

## 1. 项目边界

本仓库覆盖 A 股场内 ETF 的数据采集、特征工程、市场分析、信号研究、历史回测、稳健性诊断、组合研究和静态展示。

- 不包含实盘交易、自动下单或券商账户连接。
- 浏览器只读取 Pages 静态 JSON，不承担正式回测计算。
- 当前 ETF 样本是筛选后的代表性集合，不是全部上市 ETF；历史成员不是 point-in-time universe。
- 历史溢价率、历史规模和指数日 K 等缺失数据不做推算。

## 2. 自动化工作流依赖

~~~text
Collect ETF data (manual)
        |
        v
Build ETF features
   |             |
   v             v
Build market   Build backtest
analysis           |
   |          +---+---+
   v          v       v
Build signal  Robustness  Portfolio
research
   \             |        /
    \            |       /
     +-----------+------+
                 |
                 v
        Deploy GitHub Pages
~~~

工作流与入口：

| 阶段 | GitHub Actions | 主要输入 | 主要输出 |
|---|---|---|---|
| 采集 | .github/workflows/collect-etf-data.yml（手动） | 上游 ETF/行情/估值数据 | data/etf、data/klines、data/valuation、data/status.json |
| 特征 | build-features.yml | ETF 列表、K 线、估值 | data/features |
| 市场分析 | build-market-analysis.yml | 特征、ETF 列表、分析配置 | data/analysis |
| 信号研究 | build-signal-research.yml | 特征、K 线、市场分析、假设清单 | data/research/signal_study |
| 回测 | build-backtest.yml | 特征、K 线、回测配置 | data/backtests/momentum_top10_monthly_v1 |
| 稳健性 | build-robustness.yml | 基线回测、稳健性/回测配置 | data/robustness |
| 组合研究 | build-portfolio.yml | 基线回测、组合/回测配置 | data/portfolio、data/backtests/portfolio_* |
| Pages | deploy-pages.yml | 前端、分析/回测/组合静态数据 | GitHub Pages |

测试工作流与构建工作流分离：特征、市场分析、策略研究、采集事务、统一流水线均有独立测试入口。相关工作流支持手动运行或按输入文件变更触发。Pages 除手动/代码 push 外，还监听上述数据工作流的 workflow_run 完成事件；这是因为由 GITHUB_TOKEN 推送的数据提交不会再次触发普通 push workflow。

## 3. 统一本地入口

统一任务依赖和命令定义位于 config/pipeline.json，入口为 scripts/run_pipeline.py。

默认只打印执行计划，不会运行长任务：

~~~bash
python scripts/run_pipeline.py
~~~

从特征构建到 Pages 数据准备：

~~~bash
python scripts/run_pipeline.py --from-stage features --to-stage web --execute
~~~

从头执行，包括完整数据采集：

~~~bash
python scripts/run_pipeline.py --from-stage collection --to-stage web --execute
~~~

强制重新采集历史数据：

~~~bash
python scripts/run_pipeline.py --from-stage collection --to-stage web --execute --force
~~~

只运行回测、稳健性和组合研究：

~~~bash
python scripts/run_pipeline.py --from-stage backtest --to-stage portfolio --execute
~~~

可用参数：
- --from-stage / --to-stage：选择有序阶段区间。
- --execute：显式执行；不传时只输出计划。
- --force：对采集阶段执行 force 全量采集；未选择 collection 时拒绝运行。
- --skip-tests：跳过统一单元测试（默认运行完整测试集）。
- --config：指定流水线配置文件。

统一入口会检查当前阶段所需输入路径，逐条执行配置命令，并按阶段配置命令超时上限；遇到首个失败立即停止。每次执行会在 output/pipeline-runs/ 写入 JSON 运行记录，包含代码 commit、配置文件 SHA-256、命令、返回码、时间和最终状态。该目录是运行日志，不作为研究数据提交。

统一入口不会自动 git commit。确认结果和校验通过后，再按仓库正常 Git 流程提交。

## 4. 采集事务与失败恢复

ETF 采集通过 scripts/run_collector.py 进入 scripts/collection_transaction.py：

1. 读取当前有效 data/，在 output/.collection-transaction/data 创建隔离暂存区；优先 hard-link 复用未修改文件。
2. ETF 列表、K 线、PE/PB/PS 和任务状态都写入暂存区；每个文件写入前执行 schema/业务规则校验和原子替换。
3. 所有任务结束后，检查 ETF 列表、每只 ETF 的 K 线，以及暂存区内所有估值文件。
4. 只有整体状态为 passed 且最终数据验证通过，才将整个暂存数据目录提升为 data/。
5. 任一任务 failed/partial、存在未到重试时间的遗留失败，或最终验证失败：丢弃暂存数据，原始数据文件保持不变；只将失败任务状态写回 data/status.json。
6. force 事务失败时，暂存区中临时成功的任务不会被记录为已完成，下一次 force 不会跳过被回滚的数据任务。

采集过程不再进行分批 checkpoint commit。GitHub Actions 仅在整个事务成功时提交全部数据；失败时只提交任务状态，并上传 output/validation-report.json 作为 workflow artifact。取消任务不会触发失败状态提交。

## 5. 研究结果与版本追溯

- 回测每个 run 目录包含 summary.json、daily.json、trades.json、holdings.json 和参数快照 config.json；summary 同时嵌入完整策略配置和 universe 口径。
- 稳健性和组合研究的 definitions 文件保存对应配置快照、切分和限制说明。
- Pages manifest.json 的 data_version 是构建时使用的 Git commit，另有生成时间、最新特征日期和 universe 口径。
- 每个自动化阶段在 data/provenance/ 下写入阶段元数据：source_commit/data_version、配置 SHA-256、输入/输出路径指纹、workflow run ID 和运行链接。
- Pages 将各阶段元数据汇总为 provenance/index.json；面板顶部的“版本追溯”链接可直接查看。
- 统一本地运行记录保存代码 commit 和各配置文件 SHA-256，可将一次本地执行追溯到代码与参数版本。
- GitHub Actions run ID、commit 和 artifact 可用于定位自动化执行日志及失败报告。

## 6. 验证命令

完整单元测试：

~~~bash
python -m unittest discover -s tests -v
~~~

常用独立验证：

~~~bash
python scripts/validate_features.py
python scripts/validate_market_analysis.py
python scripts/validate_research_hypotheses.py
python scripts/validate_signal_research.py
python scripts/validate_backtest.py
python scripts/validate_robustness.py
python scripts/validate_portfolio.py
python scripts/validate_web_data.py
~~~

Pages 浏览器 smoke test 由 .github/workflows/deploy-pages.yml 在部署前执行，详见 Web 展示说明。
