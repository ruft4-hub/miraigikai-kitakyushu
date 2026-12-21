import type { DietSession } from "../types";

// 12月20日に確認した日程だけを補完。未確認期間へ閉会判定を延長しない。
export const scheduleUrl =
  "https://ssl.city.kitakyushu.lg.jp/sigikai/file_0109.html";
// 日別予定だけを公式日程から補う。開催判定は登録済みの会期に従う。
export const decemberScheduleUrl =
  "https://ssl.city.kitakyushu.lg.jp/files/001243532.pdf";
const agenda = new Map([
  ["2026-12-21", "本会議で開会、会期の決定、議案上程、再議に付する理由の説明"],
  ["2026-12-22", "本会議で質疑・付託、都市ブランド教育委員会で議案審査"],
  [
    "2026-12-23",
    "都市ブランド教育委員会で議案審査、本会議で委員長報告・質疑・討論・採決・閉会",
  ],
]);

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
    return {
      status: "会期中",
      session: current,
      agenda:
        current.session_type === "extraordinary" &&
        current.start_date === "2026-12-21" &&
        current.end_date === "2026-12-23"
          ? agenda.get(day)
          : undefined,
    };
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
