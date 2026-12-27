# React 前端重构

## 目标

将现有静态页面逐步迁移为 React + Vite + TypeScript，保持 GitHub Pages 和现有静态 JSON 数据架构。迁移期间旧版页面继续作为线上稳定版本，直到新页面通过完整验收。

## 技术基线

- React 19 + Vite 7 + TypeScript strict
- Tailwind CSS 4，采用 shadcn/ui 的设计 token、组件 API 和组合模式
- Radix Slot、class-variance-authority、clsx、tailwind-merge
- Lucide React 图标
- Zod 运行时数据契约
- Vitest + Testing Library 负责单元与组件测试
- Playwright 负责真实浏览器 E2E 和视觉回归

## 迁移原则

1. 先定义数据契约与业务行为测试，再实现页面。
2. 每个页面迁移前，记录旧版关键数据、排序、分页、交互行为。
3. 新旧页面使用同一静态 JSON 数据，禁止复制或重写数据计算口径。
4. 关键业务逻辑必须脱离 React 组件，放入可单测的纯函数或服务模块。
5. 组件测试优先通过角色、可访问名称和用户操作验证，不依赖脆弱的 CSS 选择器。
6. 页面 E2E 覆盖真实路由、刷新、加载失败、空数据和移动端布局。
7. 所有门禁通过后才切换 Pages 发布入口；旧版入口保留到迁移验收完成。

## 质量门禁

- TypeScript strict 类型检查，无 any 逃逸。
- Vitest 行覆盖率和分支覆盖率阈值。
- Testing Library 验证组件可访问性和真实交互。
- Playwright 验证关键用户旅程、移动端布局和页面错误。
- Vite 生产构建必须成功。
- 线上 Pages 部署后执行真实访问验收。
- 使用构建生成的真实 manifest 和 ETF latest 数据执行 Zod 集成契约校验，防止只测手写 fixture。
- 新 React 入口独立运行桌面/移动端 Playwright 回归，旧版 Pages 仍执行原有浏览器测试。

## 分阶段路线

1. 工程底座、设计 token、基础组件、Zod 数据契约与测试基线。
2. 静态数据服务、日期/排名/分页/收益等业务逻辑迁移，先补齐边界测试。
3. 市场总览迁移并进行新旧数据对照。
4. ETF 列表和详情迁移，重点测试排序、分页、固定列和图表。
5. 研究与回测迁移，覆盖回测指标、组合数据和详情路由。
6. Playwright 完整 E2E、视觉快照、线上验收后切换 Pages 入口。

## 当前阶段

第一阶段：新工程和测试底座已建立。React 入口暂时独立，不接管生产首页；待业务逻辑与页面测试完善后分批迁移。

### 真实数据集成测试实现

Vitest 在仓库根目录启动，集成测试通过 `process.cwd()` 定位构建生成的 `web/data` 文件；不依赖 Vite 转换后的 `import.meta.url`，并在数据构建步骤之后执行。
