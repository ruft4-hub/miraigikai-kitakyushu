// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocalCouncilVotes } from "./local-council-votes";

// DB の jsonb はキーを短い順に返すため、掲載順とは異なる順で渡す
const VOTES_2026 = {
  公明党: "○",
  緑の風: "×",
  北九州会: "○",
  変革と成長: "○",
  日本共産党: "×",
  日本維新の会: "○",
  市民とともに北九州: "○",
  "自民党・無所属の会": "○",
};

const VOTES_2025_12 = {
  公明党: "○",
  緑の風: "○",
  北九州党: "○",
  変革と成長: "×",
  日本共産党: "○",
  日本維新の会: "×",
  まるまる戸八会: "○",
  市民とともに北九州: "○",
  "自民党・無所属の会": "○",
};

function renderRows(voteSymbols: unknown) {
  render(
    <LocalCouncilVotes voteSymbols={voteSymbols} resultSourceUrl={null} />
  );
  const region = screen.getByRole("region", { name: "会派別の賛否状況" });
  return within(region)
    .getAllByText(/賛成$|反対$|データ未確認$/)
    .map((symbol) => symbol.parentElement?.textContent);
}

describe("LocalCouncilVotes", () => {
  it("2026年の8会派を会議結果の順に表示する", () => {
    expect(renderRows(VOTES_2026)).toEqual([
      "自民党・無所属の会○ 賛成",
      "公明党○ 賛成",
      "市民とともに北九州○ 賛成",
      "日本共産党× 反対",
      "北九州会○ 賛成",
      "緑の風× 反対",
      "日本維新の会○ 賛成",
      "変革と成長○ 賛成",
    ]);
  });

  it("2025年12月の9会派を会議結果の順に表示する", () => {
    expect(renderRows(VOTES_2025_12)).toEqual([
      "自民党・無所属の会○ 賛成",
      "公明党○ 賛成",
      "市民とともに北九州○ 賛成",
      "日本共産党○ 賛成",
      "北九州党○ 賛成",
      "緑の風○ 賛成",
      "まるまる戸八会○ 賛成",
      "日本維新の会× 反対",
      "変革と成長× 反対",
    ]);
  });

  it("並び順に登録のない会派も末尾に表示する", () => {
    expect(renderRows({ 新しい会派: "○", 公明党: "×" })).toEqual([
      "公明党× 反対",
      "新しい会派○ 賛成",
    ]);
  });

  it("記号が不正な会派は未確認と表示する", () => {
    expect(renderRows({ 公明党: "?" })).toEqual(["公明党データ未確認"]);
  });

  it.each([null, [], {}])("賛否データがない場合は表示しない: %j", (votes) => {
    const { container } = render(
      <LocalCouncilVotes voteSymbols={votes} resultSourceUrl={null} />
    );
    expect(container).toBeEmptyDOMElement();
  });
});
