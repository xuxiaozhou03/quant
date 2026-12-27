import { afterEach, describe, expect, it, vi } from "vitest";
import { z } from "zod";
import { createStaticDataClient, StaticDataError } from "./data-client";

const schema = z.object({ value: z.number() });
const jsonResponse = (payload: unknown, status = 200): Response => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => payload,
}) as Response;

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("createStaticDataClient", () => {
  it("uses the current global fetch when no fetcher is injected", async () => {
    const client = createStaticDataClient({ baseUrl: "/data" });
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ value: 11 }));
    vi.stubGlobal("fetch", fetcher);
    await expect(client.get("latest.json", schema)).resolves.toEqual({ value: 11 });
    expect(fetcher).toHaveBeenCalledWith("/data/latest.json", {
      headers: { Accept: "application/json" },
    });
  });

  it("joins the base URL and caches successful responses", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ value: 7 }));
    const client = createStaticDataClient({ baseUrl: "/quant/data/", fetcher });
    const first = await client.get("market/daily.json", schema);
    const second = await client.get("market/daily.json", schema);
    expect(first).toEqual({ value: 7 });
    expect(second).toBe(first);
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher).toHaveBeenCalledWith("/quant/data/market/daily.json", {
      headers: { Accept: "application/json" },
    });
  });

  it("deduplicates concurrent requests for the same path", async () => {
    let resolveResponse: ((value: Response) => void) | undefined;
    const fetcher = vi.fn(() => new Promise<Response>((resolve) => { resolveResponse = resolve; }));
    const client = createStaticDataClient({ baseUrl: "/data", fetcher });
    const first = client.get("latest.json", schema);
    const second = client.get("latest.json", schema);
    expect(fetcher).toHaveBeenCalledTimes(1);
    resolveResponse?.(jsonResponse({ value: 3 }));
    await expect(Promise.all([first, second])).resolves.toEqual([{ value: 3 }, { value: 3 }]);
  });

  it("evicts failed requests so a later call can retry", async () => {
    const fetcher = vi.fn()
      .mockResolvedValueOnce(jsonResponse({}, 503))
      .mockResolvedValueOnce(jsonResponse({ value: 9 }));
    const client = createStaticDataClient({ baseUrl: "/data", fetcher });
    await expect(client.get("retry.json", schema)).rejects.toBeInstanceOf(StaticDataError);
    await expect(client.get("retry.json", schema)).resolves.toEqual({ value: 9 });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("reports HTTP, invalid JSON and schema errors distinctly", async () => {
    const http = createStaticDataClient({ baseUrl: "/data", fetcher: vi.fn().mockResolvedValue(jsonResponse({}, 404)) });
    await expect(http.get("missing.json", schema)).rejects.toThrow("HTTP 404");

    const invalidJson = createStaticDataClient({
      baseUrl: "/data",
      fetcher: vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => { throw new Error("bad json"); } } as unknown as Response),
    });
    await expect(invalidJson.get("broken.json", schema)).rejects.toThrow("不是有效 JSON");

    const invalidSchema = createStaticDataClient({ baseUrl: "/data", fetcher: vi.fn().mockResolvedValue(jsonResponse({ value: "x" })) });
    await expect(invalidSchema.get("wrong.json", schema)).rejects.toThrow("结构校验失败");
  });

  it("wraps network errors with the failing data path", async () => {
    const client = createStaticDataClient({ baseUrl: "/data", fetcher: vi.fn().mockRejectedValue(new Error("offline")) });
    await expect(client.get("offline.json", schema)).rejects.toMatchObject({
      name: "StaticDataError",
      path: "offline.json",
    });
  });

  it.each(["", "/absolute.json", "../secret.json", "a/../secret.json", "https://example.com/data.json", "a//b.json"])(
    "rejects unsafe path %s before fetching",
    async (path) => {
      const fetcher = vi.fn();
      const client = createStaticDataClient({ baseUrl: "/data", fetcher });
      await expect(client.get(path, schema)).rejects.toThrow();
      expect(fetcher).not.toHaveBeenCalled();
    },
  );

  it("rejects an empty base URL and clears the cache on demand", async () => {
    expect(() => createStaticDataClient({ baseUrl: " " })).toThrow("baseUrl");
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ value: 1 }));
    const client = createStaticDataClient({ baseUrl: "/data", fetcher });
    await client.get("one.json", schema);
    client.clear();
    await client.get("one.json", schema);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});
