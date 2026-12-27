import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { EtfLatestSchema, ManifestSchema } from "./contracts";
import { combineEtfRows } from "./etf";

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

  it("validates and joins the real ETF latest dataset to the manifest universe", async () => {
    const [manifestRaw, latestRaw] = await Promise.all([
      readJson("manifest.json"),
      readJson("analysis/etf/latest.json"),
    ]);
    const manifest = ManifestSchema.parse(manifestRaw);
    const latest = EtfLatestSchema.parse(latestRaw);
    expect(manifest.etfs).toBeDefined();
    expect(latest.feature_date).toBe(manifest.latest_feature_date);
    expect(latest.universe.etf_count).toBe(manifest.universe.etf_count);
    const rows = combineEtfRows(manifest.etfs ?? [], latest);
    expect(rows).toHaveLength(manifest.universe.etf_count);
    expect(new Set(rows.map((row) => row.code)).size).toBe(rows.length);
    expect(rows.every((row) => typeof row.name === "string" && row.name.length > 0)).toBe(true);
  });
});
