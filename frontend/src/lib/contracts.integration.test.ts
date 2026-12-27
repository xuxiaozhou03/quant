import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { ColumnarDatasetSchema, ManifestSchema } from "./contracts";

async function readJson(relativePath: string): Promise<unknown> {
  const filePath = resolve(process.cwd(), "web", "data", relativePath);
  return JSON.parse(await readFile(filePath, "utf8")) as unknown;
}

describe("generated static data contracts", () => {
  it("validates the real manifest produced by build_web_data.py", async () => {
    const manifest = await readJson("manifest.json");
    const parsed = ManifestSchema.safeParse(manifest);
    expect(parsed.success, parsed.success ? "" : JSON.stringify(parsed.error.issues)).toBe(true);
  });

  it("validates the real ETF latest columnar dataset", async () => {
    const dataset = await readJson("analysis/etf/latest.json");
    const parsed = ColumnarDatasetSchema.safeParse(dataset);
    expect(parsed.success, parsed.success ? "" : JSON.stringify(parsed.error.issues.slice(0, 5))).toBe(true);
  });
});
