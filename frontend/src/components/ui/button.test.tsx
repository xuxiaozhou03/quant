import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Button } from "./button";

describe("Button", () => {
  it("renders its accessible name and default styling", () => {
    render(<Button>刷新数据</Button>);
    const button = screen.getByRole("button", { name: "刷新数据" });
    expect(button).toBeInTheDocument();
    expect(button.className).toContain("bg-primary");
  });

  it("fires the click handler once for a user click", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button onClick={onClick}>应用</Button>);
    await user.click(screen.getByRole("button", { name: "应用" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("does not fire when disabled", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button disabled onClick={onClick}>不可用</Button>);
    await user.click(screen.getByRole("button", { name: "不可用" }));
    expect(onClick).not.toHaveBeenCalled();
  });

  it("supports rendering a link through Radix Slot", () => {
    render(<Button asChild><a href="#/etfs">ETF 行情</a></Button>);
    expect(screen.getByRole("link", { name: "ETF 行情" })).toHaveAttribute("href", "#/etfs");
  });
});
