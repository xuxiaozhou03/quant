import { readFile } from "node:fs/promises";
import { describe, expect, it } from "vitest";
import { ColumnarDatasetSchema, ManifestSchema } from "./contracts";

async function readJson(url: URL): Promise<unknown> {
  return JSON.parse(await readFile(url, "utf8")) as unknown;
}

describe("generated static data contracts", () => {
  it("validates the real manifest produced by build_web_data.py", async () => {
    const manifest = await readJson(new URL("../../../web/data/manifest.json", import.meta.url));
    const parsed = ManifestSchema.safeParse(manifest);
    expect(parsed.success, parsed.success ? "" : JSON.stringify(parsed.error.issues)).toBe(true);
  });

  it("validates the real ETF latest columnar dataset", async () => {
    const dataset = await readJson(new URL("../../../web/data/analysis/etf/latest.json", import.meta.url));
    const parsed = ColumnarDatasetSchema.safeParse(dataset);
    expect(parsed.success, parsed.success ? "" : JSON.stringify(parsed.error.issues.slice(0, 5))).toBe(true);
  });
});
