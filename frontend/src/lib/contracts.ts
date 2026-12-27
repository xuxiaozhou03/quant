import { z } from "zod";

const DateStringSchema = z.string()
  .regex(/^\d{4}-\d{2}-\d{2}$/, "日期必须为 YYYY-MM-DD")
  .refine((value) => {
    const [year = 0, month = 0, day = 0] = value.split("-").map(Number);
    if (year === 0 || month === 0 || day === 0) return false;
    const date = new Date(Date.UTC(year, month - 1, day));
    return date.getUTCFullYear() === year
      && date.getUTCMonth() === month - 1
      && date.getUTCDate() === day;
  }, "日期不是有效的日历日期");

export const EtfManifestItemSchema = z.object({
  code: z.string().min(1),
  name: z.string().min(1),
  category_id: z.string().optional(),
  category_name: z.string().optional(),
  category_parent_name: z.string().optional(),
  scale: z.number().nullable().optional(),
  index_name: z.string().nullable().optional(),
  index_code: z.string().nullable().optional(),
  feature_date: DateStringSchema.nullable().optional(),
  feature_path: z.string().optional(),
  kline_path: z.string().optional(),
  latest_price: z.number().nullable().optional(),
  latest_amount: z.number().nullable().optional(),
  valuation_paths: z.object({
    PE: z.string().nullable().optional(),
    PB: z.string().nullable().optional(),
    PS: z.string().nullable().optional(),
  }).nullable().optional(),
  latest: z.record(z.string(), z.unknown()).nullable().optional(),
}).passthrough();

export const ManifestSchema = z.object({
  latest_feature_date: DateStringSchema,
  universe: z.object({
    etf_count: z.number().int().nonnegative(),
  }).passthrough(),
  etfs: z.array(EtfManifestItemSchema).optional(),
  datasets: z.record(z.string(), z.string().nullable()).optional(),
}).passthrough().superRefine((manifest, context) => {
  if (!manifest.etfs) return;
  const seen = new Set<string>();
  manifest.etfs.forEach((item, index) => {
    if (seen.has(item.code)) {
      context.addIssue({
        code: "custom",
        path: ["etfs", index, "code"],
        message: `ETF 代码重复：${item.code}`,
      });
    }
    seen.add(item.code);
  });
  if (manifest.universe.etf_count !== manifest.etfs.length) {
    context.addIssue({
      code: "custom",
      path: ["universe", "etf_count"],
      message: "ETF 数量与清单长度不一致",
    });
  }
});

export const ColumnarDatasetSchema = z.object({
  fields: z.array(z.string().min(1)),
  data: z.array(z.array(z.unknown())),
}).superRefine((dataset, context) => {
  const fieldSet = new Set<string>();
  dataset.fields.forEach((field, index) => {
    if (fieldSet.has(field)) {
      context.addIssue({
        code: "custom",
        path: ["fields", index],
        message: `字段重复：${field}`,
      });
    }
    fieldSet.add(field);
  });
  dataset.data.forEach((row, index) => {
    if (row.length !== dataset.fields.length) {
      context.addIssue({
        code: "custom",
        path: ["data", index],
        message: `第 ${index + 1} 行字段数与 fields 不一致`,
      });
    }
  });
});

export const EtfLatestSchema = z.object({
  schema_version: z.number().int().positive(),
  dataset: z.literal("etf_latest"),
  feature_date: DateStringSchema,
  universe: z.object({
    etf_count: z.number().int().nonnegative(),
    membership_mode: z.string(),
  }).passthrough(),
  fields: z.array(z.string().min(1)),
  data: z.array(z.array(z.unknown())),
}).passthrough().superRefine((dataset, context) => {
  const seen = new Set<string>();
  dataset.fields.forEach((field, index) => {
    if (seen.has(field)) context.addIssue({ code: "custom", path: ["fields", index], message: `字段重复：${field}` });
    seen.add(field);
  });
  dataset.data.forEach((row, index) => {
    if (row.length !== dataset.fields.length) {
      context.addIssue({ code: "custom", path: ["data", index], message: `第 ${index + 1} 行字段数与 fields 不一致` });
    }
  });
  if (dataset.data.length !== dataset.universe.etf_count) {
    context.addIssue({ code: "custom", path: ["data"], message: "ETF latest 行数与样本数量不一致" });
  }
});

export type EtfManifestItem = z.infer<typeof EtfManifestItemSchema>;
export type Manifest = z.infer<typeof ManifestSchema>;
export type ColumnarDataset = z.infer<typeof ColumnarDatasetSchema>;
export type EtfLatestDataset = z.infer<typeof EtfLatestSchema>;


const EtfHistorySchema = z.object({
  code: z.string().min(1),
  fields: z.array(z.string().min(1)),
  data: z.array(z.array(z.unknown())),
}).passthrough().superRefine((dataset, context) => {
  const seen = new Set<string>();
  dataset.fields.forEach((field, index) => {
    if (seen.has(field)) context.addIssue({ code: "custom", path: ["fields", index], message: `字段重复：${field}` });
    seen.add(field);
  });
  const dateIndex = dataset.fields.indexOf("date");
  if (dateIndex < 0) context.addIssue({ code: "custom", path: ["fields"], message: "历史序列缺少 date 字段" });
  dataset.data.forEach((row, index) => {
    if (row.length !== dataset.fields.length) {
      context.addIssue({ code: "custom", path: ["data", index], message: `第 ${index + 1} 行字段数与 fields 不一致` });
    }
    if (dateIndex >= 0 && typeof row[dateIndex] !== "string") {
      context.addIssue({ code: "custom", path: ["data", index, dateIndex], message: "历史序列日期必须是字符串" });
    }
  });
});

export const EtfKlineSchema = EtfHistorySchema;
export const EtfFeatureHistorySchema = EtfHistorySchema;
export type EtfHistoryDataset = z.infer<typeof EtfHistorySchema>;
