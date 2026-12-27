import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Badge } from "./badge";

describe("Badge", () => {
  it("renders text with the default variant", () => {
    render(<Badge>最新</Badge>);
    expect(screen.getByText("最新").className).toContain("bg-primary");
  });

  it("supports secondary and outline variants", () => {
    const { rerender } = render(<Badge variant="secondary">已完成</Badge>);
    expect(screen.getByText("已完成").className).toContain("bg-secondary");
    rerender(<Badge variant="outline">待运行</Badge>);
    expect(screen.getByText("待运行").className).toContain("text-foreground");
  });
});
