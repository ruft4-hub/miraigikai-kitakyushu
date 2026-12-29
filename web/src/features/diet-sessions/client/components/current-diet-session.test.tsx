// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { scheduleUrl } from "../../shared/utils/council-calendar";
import { CurrentDietSession } from "./current-diet-session";

afterEach(cleanup);
const previous = {
  id: "x",
  name: "冬の臨時会",
  slug: null,
  source_url: null,
  shugiin_url: null,
  session_type: "extraordinary",
  start_date: "2030-12-29",
  end_date: "2030-12-31",
  is_active: false,
  is_sample: false,
  created_at: "",
  updated_at: "",
} as const;
const now = new Date(2031, 0, 1);
it("年明けは直近の登録情報だけを案内し閉会を断定しない", () => {
  const { container } = render(
    <CurrentDietSession session={null} previous={previous} now={now} />
  );
  expect(container.textContent).toContain(
    "直近の登録会期冬の臨時会2030/12/29 〜 から2030/12/31まで"
  );
  expect(container.textContent).not.toMatch(/閉会|確認中|会期中/);
  expect(
    screen
      .getByRole("link", { name: "公式日程を確認する" })
      .getAttribute("href")
  ).toBe(scheduleUrl);
});
it("最終日も会期中の表示を優先する", () => {
  const { container } = render(
    <CurrentDietSession
      session={previous}
      previous={previous}
      now={new Date(2030, 11, 31, 23, 59)}
    />
  );
  expect(container.textContent).toContain("臨時会 会期中");
  expect(screen.getByRole("progressbar")).toBeTruthy();
});
it("取得失敗やサンプル、未来の日付を直近扱いしない", () => {
  for (const props of [
    { session: undefined, previous },
    { session: null, previous: { ...previous, is_sample: true } },
    { session: null, previous: null },
    { session: null, previous: { ...previous, end_date: "2031-01-05" } },
  ]) {
    const { container, unmount } = render(
      <CurrentDietSession {...props} now={now} />
    );
    expect(container.textContent).toContain("開催状況を確認中");
    unmount();
  }
});
