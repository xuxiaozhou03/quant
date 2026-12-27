import type { ZodType } from "zod";

export class StaticDataError extends Error {
  constructor(message: string, readonly path: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "StaticDataError";
  }
}

export interface StaticDataClientOptions {
  baseUrl: string;
  fetcher?: typeof fetch;
}

export interface StaticDataClient {
  get<T>(path: string, schema: ZodType<T>): Promise<T>;
  clear(): void;
}

function normalizeBaseUrl(baseUrl: string): string {
  const trimmed = baseUrl.trim();
  if (!trimmed) throw new Error("静态数据 baseUrl 不能为空");
  return `${trimmed.replace(/\/+$/, "")}/`;
}

function normalizePath(path: string): string {
  const trimmed = path.trim();
  if (!trimmed || trimmed.startsWith("/") || /^[a-z][a-z\d+.-]*:/i.test(trimmed)) {
    throw new Error("静态数据路径必须是相对路径");
  }
  const segments = trimmed.split("/");
  if (segments.some((segment) => !segment || segment === "." || segment === "..")) {
    throw new Error("静态数据路径包含非法片段");
  }
  return segments.map(encodeURIComponent).join("/");
}

export function createStaticDataClient(options: StaticDataClientOptions): StaticDataClient {
  const baseUrl = normalizeBaseUrl(options.baseUrl);
  const fetcher = options.fetcher ?? ((input, init) => fetch(input, init));
  const cache = new Map<string, Promise<unknown>>();

  return {
    get<T>(path: string, schema: ZodType<T>): Promise<T> {
      let safePath: string;
      try {
        safePath = normalizePath(path);
      } catch (error) {
        return Promise.reject(error);
      }
      const url = `${baseUrl}${safePath}`;
      const cached = cache.get(url);
      if (cached) return cached as Promise<T>;

      const request = (async (): Promise<T> => {
        let response: Response;
        try {
          response = await fetcher(url, { headers: { Accept: "application/json" } });
        } catch (error) {
          throw new StaticDataError("静态数据请求失败", path, { cause: error });
        }
        if (!response.ok) {
          throw new StaticDataError(`静态数据请求失败：HTTP ${response.status}`, path);
        }
        let payload: unknown;
        try {
          payload = await response.json() as unknown;
        } catch (error) {
          throw new StaticDataError("静态数据不是有效 JSON", path, { cause: error });
        }
        const parsed = schema.safeParse(payload);
        if (!parsed.success) {
          throw new StaticDataError(`静态数据结构校验失败：${parsed.error.issues[0]?.message ?? "未知错误"}`, path, { cause: parsed.error });
        }
        return parsed.data;
      })();

      cache.set(url, request);
      void request.catch(() => {
        if (cache.get(url) === request) cache.delete(url);
      });
      return request;
    },
    clear(): void {
      cache.clear();
    },
  };
}

const defaultBaseUrl = `${import.meta.env.BASE_URL}data/`;

export const staticDataClient = createStaticDataClient({ baseUrl: defaultBaseUrl });

export function getStaticJson<T>(path: string, schema: ZodType<T>): Promise<T> {
  return staticDataClient.get(path, schema);
}
