import { expect, it } from "vitest";
import { councilCalendar } from "./council-calendar";
import { calculateSessionProgress } from "./session-progress";

const meeting = {
  name: "令和8年12月臨時会",
  start_date: "2026-12-21",
  end_date: "2026-12-23",
  is_sample: false,
  session_type: "extraordinary",
  id: "1",
  slug: null,
  shugiin_url: null,
  source_url: null,
  is_active: false,
  created_at: "",
  updated_at: "",
} as const;
it("確認済みの閉会期間と未登録の臨時会、取得エラーを区別する", () => {
  expect(councilCalendar("2026-12-20", null).status).toBe("閉会中");
  expect(councilCalendar("2026-12-20", undefined).status).toBe(
    "開催状況を確認中"
  );
  for (const d of ["21", "22", "23"]) {
    expect(councilCalendar(`2026-12-${d}`, null)).toMatchObject({
      status: "開催状況を確認中",
      notice: "令和8年12月臨時会の本会議予定日です。",
    });
  }
  expect(councilCalendar("2026-12-24", null)).toEqual({
    status: "開催状況を確認中",
  });
  expect(councilCalendar("2026-12-20", null).notice).toContain("21日〜23日");
});
it("登録された臨時会の日程、初日、最終日を扱う", () => {
  expect(councilCalendar("2026-12-21", meeting).session?.name).toBe(
    meeting.name
  );
  expect(councilCalendar("2026-12-22", meeting).status).toBe("会期中");
  expect(
    calculateSessionProgress(meeting, new Date(2026, 11, 21)).daysLeft
  ).toBe(2);
  expect(
    calculateSessionProgress(meeting, new Date(2026, 11, 22)).percentage
  ).toBe(50);
  expect(councilCalendar("2026-12-23", meeting).status).toBe("会期中");
  expect(calculateSessionProgress(meeting, new Date(2026, 11, 23))).toEqual({
    daysLeft: 0,
    percentage: 100,
  });
  expect(councilCalendar("2026-12-24", meeting).session).toBeUndefined();
  expect(
    councilCalendar("2026-12-22", { ...meeting, is_sample: true }).session
  ).toBeUndefined();
});
it("定例会と臨時会の区別で開催判定を変えない", () => {
  expect(
    councilCalendar("2026-12-03", {
      ...meeting,
      session_type: "regular",
      start_date: "2026-12-03",
      end_date: "2026-12-11",
    }).status
  ).toBe("会期中");
});
