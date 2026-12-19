import type { DietSession } from "../types";

// 12月20日に確認した日程だけを補完。未確認期間へ閉会判定を延長しない。
export const scheduleUrl =
  "https://ssl.city.kitakyushu.lg.jp/sigikai/file_0109.html";
export function councilCalendar(
  day: string,
  current: DietSession | null | undefined
) {
  if (
    current &&
    !current.is_sample &&
    current.start_date <= day &&
    day <= current.end_date
  )
    return { status: "会期中", session: current };
  if (current === null && day >= "2026-12-12" && day <= "2026-12-20")
    return {
      status: "閉会中",
      notice: "12月21日〜23日は臨時会の予定です。",
    };
  if (day >= "2026-12-21" && day <= "2026-12-23")
    return {
      status: "開催状況を確認中",
      notice: "令和8年12月臨時会の本会議予定日です。",
    };
  return { status: "開催状況を確認中" };
}
