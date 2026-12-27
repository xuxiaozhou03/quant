import { Activity, BarChart3, FlaskConical, LayoutDashboard } from "lucide-react";
import { Badge } from "./components/ui/badge";
import { Button } from "./components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./components/ui/card";

const navigation = [
  { label: "市场", icon: LayoutDashboard, active: true },
  { label: "ETF", icon: BarChart3, active: false },
  { label: "研究", icon: FlaskConical, active: false },
  { label: "回测", icon: Activity, active: false },
];

export default function App() {
  return (
    <main className="min-h-screen bg-background text-foreground">
      <div className="mx-auto flex min-h-screen w-full max-w-5xl flex-col px-4 pb-24 pt-6 sm:px-6">
        <header className="flex items-center justify-between border-b border-border pb-5">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">Quant workspace</p>
            <h1 className="mt-1 text-xl font-semibold tracking-tight">前端重构工作台</h1>
          </div>
          <Badge variant="outline">React · TypeScript</Badge>
        </header>

        <nav aria-label="主导航" className="mt-5 grid grid-cols-4 gap-2">
          {navigation.map(({ label, icon: Icon, active }) => (
            <div key={label} className={active ? "flex items-center justify-center gap-2 rounded-lg bg-primary px-3 py-2.5 text-sm font-medium text-primary-foreground" : "flex items-center justify-center gap-2 rounded-lg px-3 py-2.5 text-sm text-muted-foreground"}>
              <Icon aria-hidden="true" className="size-4" />
              <span>{label}</span>
            </div>
          ))}
        </nav>

        <section className="mt-8">
          <div className="mb-5 flex items-end justify-between gap-3">
            <div>
              <p className="text-sm text-muted-foreground">Design system / Foundation</p>
              <h2 className="mt-1 text-2xl font-semibold tracking-tight">组件与视觉基线</h2>
            </div>
            <Button size="sm" variant="outline">组件规范</Button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardDescription>UI 基础</CardDescription>
                  <Badge variant="secondary">已建立</Badge>
                </div>
                <CardTitle>shadcn 风格组件</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-6 text-muted-foreground">以 Tailwind CSS、Radix Slot 和 class-variance-authority 为基础，统一按钮、卡片、标签等交互和视觉规范。</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button size="sm">主要操作</Button>
                  <Button size="sm" variant="secondary">次要操作</Button>
                  <Button size="sm" variant="outline">描边操作</Button>
                  <Button size="sm" variant="ghost">轻量操作</Button>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardDescription>质量门禁</CardDescription>
                <CardTitle>测试优先迁移</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3 text-sm">
                  {["TypeScript strict 类型检查", "Vitest 单元与组件测试", "Zod 静态数据契约校验", "Playwright 浏览器回归"].map((item) => (
                    <div key={item} className="flex items-center gap-2 text-muted-foreground">
                      <span className="size-1.5 rounded-full bg-emerald-600" />
                      {item}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>
          <p className="mt-5 text-xs leading-5 text-muted-foreground">这是独立的迁移开发入口，不会覆盖当前 GitHub Pages 线上页面。业务页面将在测试基线建立后逐个迁入。</p>
        </section>
      </div>
      <nav aria-label="移动端底部导航" className="fixed inset-x-0 bottom-0 grid grid-cols-4 border-t border-border bg-background/95 px-2 pb-[max(env(safe-area-inset-bottom),0.5rem)] pt-2 backdrop-blur sm:hidden">
        {navigation.map(({ label, icon: Icon, active }) => (
          <div key={label} className={active ? "flex flex-col items-center gap-1 py-1 text-xs font-medium text-primary" : "flex flex-col items-center gap-1 py-1 text-xs text-muted-foreground"}>
            <Icon aria-hidden="true" className="size-5" />
            {label}
          </div>
        ))}
      </nav>
    </main>
  );
}
