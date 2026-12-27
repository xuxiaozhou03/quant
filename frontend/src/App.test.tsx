import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";

describe("frontend foundation app", () => {
  it("renders the four product areas in the accessible navigation", () => {
    render(<App />);
    const navigation = screen.getByRole("navigation", { name: "主导航" });
    expect(navigation).toBeInTheDocument();
    for (const label of ["市场", "ETF", "研究", "回测"]) {
      expect(navigation).toHaveTextContent(label);
    }
  });

  it("communicates that this is a migration workspace, not production data", () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: "前端重构工作台" })).toBeInTheDocument();
    expect(screen.getByText(/不会覆盖当前 GitHub Pages 线上页面/)).toBeInTheDocument();
  });
});
