import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./card";

describe("Card composition", () => {
  it("renders semantic title, description and content", () => {
    render(
      <Card>
        <CardHeader>
          <CardTitle>市场宽度</CardTitle>
          <CardDescription>当日上涨与下跌数量</CardDescription>
        </CardHeader>
        <CardContent>上涨 120 / 下跌 80</CardContent>
      </Card>,
    );
    expect(screen.getByRole("heading", { name: "市场宽度" })).toBeInTheDocument();
    expect(screen.getByText("当日上涨与下跌数量")).toBeInTheDocument();
    expect(screen.getByText("上涨 120 / 下跌 80")).toBeInTheDocument();
  });

  it("allows consumer border color utilities to override the semantic default", () => {
    const { container } = render(<Card className="border-red-500">内容</Card>);
    expect(container.firstChild).toHaveClass("rounded-xl", "border-red-500", "bg-card");
    expect(container.firstChild).not.toHaveClass("border-border");
  });
});
