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
5. 运行 `scripts/test_web_smoke.mjs`，使用 Playwright Chromium 启动本地静态站点，覆盖总览/ETF/分析/回测路由、搜索排序分页、详情区间、日期筛选、回测深链接刷新、桌面/移动端布局，以及空 universe、缺失字段、manifest 失败和详情资源 404。
6. 上传 `web/` 为 Pages artifact 并部署。

首次启用时，在 GitHub 仓库 Settings → Pages 将 Build and deployment 的 Source 设为 GitHub Actions。部署成功后站点地址为：

`https://xuxiaozhou03.github.io/quant/`

工作流由前端或已发布数据变化触发，也支持手动运行。Pages 发布只包含静态公开数据；不得将密钥、令牌、个人信息或私有研究文件复制进 `web/data/`。

## 5. 失败与性能处理

- Manifest 或静态 JSON 缺失时，页面显示错误，不伪造空数据或零值。
- ETF 历史数据按详情页按需加载，使用浏览器 HTTP 缓存。
- 大表格分页，避免一次渲染整个 ETF universe。
- 前端不依赖外部图表 CDN，图表由本地 SVG 绘制。
- 数据发布和站点部署串行执行，避免并发部署覆盖。


## 6. 浏览器自动化验收

Pages 部署前 CI 必须通过浏览器 smoke test。测试使用与线上相同的静态构建产物，不连接后端或外部数据服务。

覆盖范围：
- 页面：市场总览、ETF 列表/详情、市场分析、回测列表/详情。
- 交互：ETF 搜索、排序、分页、详情历史区间、分析日期范围、回测详情导航。
- 路由：回测详情 hash 深链接刷新后保持当前页面。
- 视口：桌面布局与 390×844 移动视口；移动页面不得出现横向溢出。
- 数据健壮性：空 ETF universe、特征字段缺失、manifest 请求失败、ETF 详情静态文件 404。
- 运行质量：捕获未处理 JavaScript 异常和正常场景下失败的静态数据请求。

运行命令（CI 环境需先安装 Playwright Chromium 并启动本地静态文件服务器）：

`node scripts/test_web_smoke.mjs`

最近一次 smoke test 覆盖 442 只 ETF、13 个回测运行；7 个页面/路由场景、5 类交互和 4 类异常/边界场景均通过，未发现页面异常或正常数据请求失败。


## 7. 研究版本追溯

当仓库中存在 data/provenance/ 阶段元数据时，build_web_data.py 会复制元数据并生成 provenance/index.json。桌面端顶部、移动端页脚的“版本追溯”链接会在 manifest 声明该索引时显示，可查看各阶段生成时间、源 commit、配置指纹和 GitHub Actions run 信息。manifest.data_version 则标识当前 Pages 静态数据构建所使用的仓库 commit。

## 8. 移动端产品改版（第一版）

- 主导航调整为市场、ETF、研究、回测四个独立模块；页面以手机竖屏为主要设计目标。
- 市场总览支持交易日期切换，使用市场日度统计和按日期构建的涨跌榜、细分类统计。
- ETF 行情采用单行紧凑表格，显示最新收盘价、当日/阶段收益和成交额，支持细分类筛选、排序与 100/200/500 条分页。
- ETF 分类由静态规则按 ETF 名称和跟踪指数分配唯一叶子分类；分类字典与规则见 `scripts/build_web_data.py`，审查后可进一步加入人工覆盖表。
- 构建脚本额外生成 `market/daily_leaders/index.json` 及按年份拆分的快照文件，每个交易日只保存涨跌幅前十、后十及细分类统计，避免复制整份 ETF 历史特征。
- 完整产品口径、分类结构和已知限制见 `docs/mobile-product-design.md`。
