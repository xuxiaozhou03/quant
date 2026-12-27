import { z } from "zod";

const DateStringSchema = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "日期必须为 YYYY-MM-DD");

export const EtfManifestItemSchema = z.object({
  code: z.string().min(1),
  name: z.string().min(1),
  category_name: z.string().optional(),
  latest: z.record(z.string(), z.unknown()).optional(),
}).passthrough();

export const ManifestSchema = z.object({
  latest_feature_date: DateStringSchema,
  universe: z.object({
    etf_count: z.number().int().nonnegative(),
  }).passthrough(),
  etfs: z.array(EtfManifestItemSchema).optional(),
  datasets: z.record(z.string(), z.string()).optional(),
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

export type EtfManifestItem = z.infer<typeof EtfManifestItemSchema>;
export type Manifest = z.infer<typeof ManifestSchema>;
export type ColumnarDataset = z.infer<typeof ColumnarDatasetSchema>;
