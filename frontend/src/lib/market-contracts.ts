import { z } from "zod";

export const MarketDailySchema = z.object({
  fields: z.array(z.string()),
  data: z.array(z.array(z.unknown())),
}).superRefine((dataset, context) => {
  dataset.data.forEach((row, index) => {
    if (row.length !== dataset.fields.length) {
      context.addIssue({ code: "custom", path: ["data", index], message: `第 ${index + 1} 行字段数与 fields 不一致` });
    }
  });
});

const LeaderItemSchema = z.object({
  code: z.string().min(1),
  name: z.string().min(1),
  category_id: z.string().nullable().optional(),
  category_name: z.string().nullable().optional(),
  category_parent_name: z.string().nullable().optional(),
  return_1d: z.number().nullable(),
  return_5d: z.number().nullable().optional(),
  return_20d: z.number().nullable().optional(),
  return_60d: z.number().nullable().optional(),
});

const CategorySnapshotSchema = z.object({
  category_id: z.string(),
  category_parent_name: z.string(),
  category_name: z.string(),
  count: z.number().int().nonnegative(),
  advancers: z.number().int().nonnegative(),
  decliners: z.number().int().nonnegative(),
  mean_return_1d: z.number().nullable(),
  median_return_1d: z.number().nullable(),
});

export const MarketLeadersIndexSchema = z.object({
  schema_version: z.number(),
  years: z.record(z.string(), z.string()),
});

export const MarketLeadersYearSchema = z.object({
  schema_version: z.number(),
  dates: z.array(z.object({
    date: z.string(),
    sample_count: z.number().int().nonnegative(),
    top: z.array(LeaderItemSchema),
    bottom: z.array(LeaderItemSchema),
    categories: z.array(CategorySnapshotSchema),
  })),
});

export type MarketLeaderItem = z.infer<typeof LeaderItemSchema>;
export type MarketCategorySnapshot = z.infer<typeof CategorySnapshotSchema>;
export type MarketLeadersYear = z.infer<typeof MarketLeadersYearSchema>;
