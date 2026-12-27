import { columnarToRows, type DataRow } from "./market";
import type { EtfLatestDataset, EtfManifestItem } from "./contracts";

export type EtfTableRow = EtfManifestItem & DataRow & {
  code: string;
  name: string;
  category_id?: string;
  category_name?: string;
  category_parent_name?: string;
};

export function combineEtfRows(
  metadata: EtfManifestItem[],
  latest: EtfLatestDataset,
): EtfTableRow[] {
  const features = new Map(
    columnarToRows(latest).map((row) => [String(row.code), row]),
  );
  return metadata.map((item) => {
    const feature = features.get(item.code) ?? item.latest ?? {};
    return {
      ...feature,
      ...item,
      code: item.code,
      name: item.name,
    } as EtfTableRow;
  });
}
