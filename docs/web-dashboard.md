# GitHub Pages 静态研究面板

## 1. 架构约束

- 纯静态 HTML/CSS/JavaScript，无服务端、API、数据库、云函数或 SSR。
- 浏览器直接读取 Pages 发布的 JSON 文件；页面只做展示、筛选、排序和图表。
- 正式采集、特征计算、市场分析和回测继续由仓库脚本与 GitHub Actions 生成。
- 页面不执行策略回测，也不生成新的研究数据。
- 使用相对 URL 和 hash 路由，兼容 GitHub Pages project site 的 `/quant/` base path。
- `web/data/` 是 CI 构建时生成的发布副本，已加入 `.gitignore`，不提交到源代码仓库。

## 2. 发布数据范围

`scripts/build_web_data.py` 将页面需要的数据复制到 `web/data/`：

- ETF 列表、最新横截面快照、市场每日分析和分析定义；
- 全部 ETF 历史特征与前复权 K 线；
- 指数 PE/PB/PS 历史估值；
- 回测净值、交易、持仓和配置；
- 稳健性、组合场景、相关性和分阶段诊断结果；
- 数据状态与自动生成的 `manifest.json`。

当前 ETF 特征 JSON 是发布数据体积的主要部分；采用按需加载，ETF 详情只在打开时加载对应 ETF 文件。首页和列表先加载 manifest、最新横截面和市场日序列，不会一次性请求所有 ETF 历史文件。

Manifest 包含数据版本、生成时间、最新特征日期、ETF universe 口径、ETF 文件路径和回测运行索引。Universe 明确标记为当前筛选集合，不是历史 point-in-time 成分。

## 3. 页面

- 市场总览：市场状态、上涨比例、横截面中位收益/波动、领先 ETF。
- ETF 市场：搜索、排序、分页和全市场排名。
- ETF 详情：前复权收盘价、历史特征、跟踪指数 PE/PB/PS。
- 市场分析：市场广度、收益、波动和状态历史。
- 回测与组合：净值、回撤、交易、持仓、成本、集中度和组合场景。

## 4. 构建与部署

工作流：`.github/workflows/deploy-pages.yml`

1. 检出 main 分支。
2. 运行 `scripts/build_web_data.py`，生成静态数据副本和 manifest。
3. 运行 `scripts/validate_web_data.py`，检查 manifest 引用的文件是否齐全。
4. 使用 `node --check` 验证前端 JavaScript 语法。
5. 上传 `web/` 为 Pages artifact 并部署。

首次启用时，在 GitHub 仓库 Settings → Pages 将 Build and deployment 的 Source 设为 GitHub Actions。部署成功后站点地址为：

`https://xuxiaozhou03.github.io/quant/`

工作流由前端或已发布数据变化触发，也支持手动运行。Pages 发布只包含静态公开数据；不得将密钥、令牌、个人信息或私有研究文件复制进 `web/data/`。

## 5. 失败与性能处理

- Manifest 或静态 JSON 缺失时，页面显示错误，不伪造空数据或零值。
- ETF 历史数据按详情页按需加载，使用浏览器 HTTP 缓存。
- 大表格分页，避免一次渲染整个 ETF universe。
- 前端不依赖外部图表 CDN，图表由本地 SVG 绘制。
- 数据发布和站点部署串行执行，避免并发部署覆盖。
