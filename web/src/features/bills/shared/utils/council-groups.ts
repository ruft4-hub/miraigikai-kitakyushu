import type { BillTag } from "../types";

export const councilLabels = [
  "子育て・教育",
  "福祉・医療",
  "財政・予算",
  "まちづくり・産業",
  "文化・観光・スポーツ",
  "市政・防災・環境",
];

export function councilCategories(tags: BillTag[]) {
  return councilLabels.flatMap((label) =>
    tags.filter((t) => t.label === label).slice(0, 1)
  );
}

// 複数指定の際も掲載順で最初の分類に統一。分類外の検索用タグには触れない。
export function singleCategoryTags(tags: BillTag[]) {
  const [category] = councilCategories(tags);
  const other = tags.filter((t) => !councilLabels.includes(t.label));
  return category ? [category, ...other] : other;
}

export function councilGroups<T extends { id: string; tagIds: string[] }>(
  tags: BillTag[],
  rows: T[]
) {
  const remaining = new Map(rows.map((b) => [b.id, b]));
  const groups = councilCategories(tags)
    .map((tag) => {
      const bills = Array.from(remaining.values()).filter((b) =>
        b.tagIds.includes(tag.id)
      );
      for (const b of bills) remaining.delete(b.id);
      return { tag, bills };
    })
    .filter((g) => g.bills.length);
  // 登録漏れを別の分野へ誤分類したり非表示にしたりしない。
  if (remaining.size)
    groups.push({
      tag: { id: "other", label: "その他の議案" },
      bills: Array.from(remaining.values()),
    });
  return groups;
}
