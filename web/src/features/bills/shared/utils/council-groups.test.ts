import { expect, it } from "vitest";
import {
  councilGroups,
  councilLabels,
  singleCategoryTags,
} from "./council-groups";

const tags = councilLabels.map((label, i) => ({ id: String(i), label }));
it("複数登録・重複IDでも表示順で1件。注目情報と元のタグを保全し0件は省く", () => {
  const b = { id: "1", featured: true, tagIds: ["1", "1", "0"] };
  const result = councilGroups([...tags].reverse(), [b, b]);
  expect(result).toEqual([{ tag: tags[0], bills: [b] }]);
  expect(b).toEqual({ id: "1", featured: true, tagIds: ["1", "1", "0"] });
});
it("検索とカードで同じ分類を優先し、別の検索用タグを残す", () => {
  const other = { id: "x", label: "地域" };
  expect(singleCategoryTags([other, tags[4], tags[1], tags[1]])).toEqual([
    tags[1],
    other,
  ]);
});
it("新しい会期も件数を均等化せず、未設定は誤分類しない", () => {
  const bills = Array.from({ length: 7 }, (_, i) => ({
    id: String(i),
    tagIds: [String(i % 6)],
  }));
  const result = councilGroups(tags, bills);
  expect(result.map((g) => g.bills.length)).toEqual([2, 1, 1, 1, 1, 1]);
  expect(result.flatMap((g) => g.bills)).toHaveLength(7);
  const b = { id: "8", tagIds: [] };
  expect(councilGroups(tags, [b])[0].bills).toEqual([b]);
  expect(councilGroups(tags, [])).toEqual([]);
});
