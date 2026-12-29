import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { amount } from "./amount";
import { parseMarkdown } from "./index";

it.each([
  ["9,800円", "9,800円"],
  ["9999円", "9,999円"],
  ["10,000円", "1万円"],
  ["350,000,000円", "3億5,000万円"],
  ["466,203,384円", "4億6,620万3,384円"],
  ["100,000,000円", "1億円"],
  ["12,345,000円", "1,234万5,000円"],
  ["500,000円", "50万円"],
  ["100,000,001円", "1億1円"],
  ["-12,345.67円", "-1万2,345.67円"],
  ["△1,000,000千円", "△10億円"],
  ["+10.00001千円", "+1万0.01円"],
  ["約10,010千円", "約1,001万円"],
  ["1,000,000,000,001円", "10,000億1円"],
  ["90,071,992,547,409,931円", "900,719,925億4,740万9,931円"],
  ["3億5,000万円", "3億5,000万円"],
  ["0千円", "0円"],
  ["12.50万円", "12万5,000円"],
  ["2億円", "2億円"],
  ["約166万円（1,659,234円）", "165万9,234円"],
  ["22億2,090万円（2,220,900,000円）", "22億2,090万円"],
  ["純利益373,514円（約37.35万円）", "純利益37万3,514円"],
  ["23億8,719万5千円増額", "23億8,719万5,000円増額"],
  ["約0.000000001億円", "約0.1円"],
  ["▲10000.005円", "▲1万0.005円"],
  ["−35,000円", "−3万5,000円"],
  ["1億0万0円", "1億円"],
])("単一表示と再換算防止 %s", (raw, expected) => {
  expect(amount(raw)).toBe(expected);
  expect(amount(expected)).toBe(expected);
});
it("単位の優先順位と数値のない項目・矛盾の保全", () => {
  expect(amount("350,000", "千円")).toBe("3億5,000万円");
  expect(amount("350,000円", "千円")).toBe("35万円");
  for (const text of [
    "350,000",
    "12,34円",
    "決算は350,000円です。",
    "1億円（500円）",
    "約1万円（9億円）",
    "100円＋税",
    "円",
  ])
    expect(amount(text)).toBeUndefined();
});
it("表の見出しと項目のみ整形し、文章・引用・期間を維持", async () => {
  const html = renderToStaticMarkup(
    await parseMarkdown(
      "本文は350,000,000円です。\n\n> 予算：350,000,000円\n\n- 補正：+100,000円\n\n|金額（千円）|面積|期間|\n|---|---|---|\n|350,000|123456|2027年4月1日から2032年3月31日まで|"
    )
  );
  const text = html.replace(/<[^>]+>/g, "");
  expect(text).toContain("本文は350,000,000円です。");
  expect(text).toContain("予算：350,000,000円");
  expect(text).toContain("補正：+10万円");
  expect(text).toContain("3億5,000万円");
  expect(text).not.toContain("金額（千円）");
  expect(html).not.toContain("bill-conversion");
  expect(html).toContain('<td role="cell" data-heading="面積">123456</td>');
  expect(html).toContain("2027/04/01");
  expect(html).toContain("2032/03/31");
  expect(html).toContain('aria-hidden="true"> 〜 </span>');
  expect(html).toContain('aria-hidden="true"');
  expect(html).toContain('class="sr-only">から');
});
it("見出し直後の単位を換算元と示す", async () => {
  const html = renderToStaticMarkup(
    await parseMarkdown(
      "補正（単位：千円）。\n\n|区分|補正額|\n|---|---|\n|支出|+500|"
    )
  );
  expect(html).toContain("換算前の単位：千円");
  expect(html).toContain("+50万円");
});
