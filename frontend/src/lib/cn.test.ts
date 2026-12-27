import { describe, expect, it } from "vitest";
import { cn } from "./cn";

describe("cn", () => {
  it("combines conditional class values", () => {
    expect(cn("flex", false && "hidden", ["items-center", "gap-2"])).toBe("flex items-center gap-2");
  });

  it("resolves conflicting Tailwind utilities by keeping the last value", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
  });
});
