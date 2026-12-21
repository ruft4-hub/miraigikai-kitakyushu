import { Progress } from "@/components/ui/progress";
import { formatDateWithDots } from "@/lib/utils/date";
import type { DietSession } from "../../shared/types";
import {
  councilCalendar,
  decemberScheduleUrl,
  scheduleUrl,
} from "../../shared/utils/council-calendar";
import { calculateSessionProgress } from "../../shared/utils/session-progress";

export function CurrentDietSession({
  session,
  now,
}: {
  session: DietSession | null | undefined;
  now: Date;
}) {
  const day = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");
  const info = councilCalendar(day, session);
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 font-bold">
        <span className="text-sm">本日は</span>
        <strong className="rounded-full border border-amber-300 bg-white px-3 py-1 text-base text-primary-accent">
          {info.session?.session_type === "extraordinary"
            ? "臨時会 会期中"
            : info.status}
        </strong>
        {info.session && <span>{info.session.name}</span>}
        <a
          className="ml-auto text-xs font-medium text-primary-accent underline underline-offset-4"
          href={info.agenda ? decemberScheduleUrl : scheduleUrl}
          target="_blank"
          rel="noopener noreferrer"
        >
          公式日程を確認
        </a>
      </div>
      {info.agenda && (
        <div className="text-sm">
          <p>
            <strong>本日の予定：</strong>
            {info.agenda}
          </p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2 font-medium text-primary-accent underline underline-offset-4">
            <a href={scheduleUrl} target="_blank" rel="noopener noreferrer">
              中継案内
            </a>
            <a
              href="https://smart.discussvision.net/smart/tenant/kitakyushu/WebView/rd/council_1.html"
              target="_blank"
              rel="noopener noreferrer"
            >
              議会中継を見る
            </a>
          </div>
        </div>
      )}
      {info.notice && <p className="text-sm">{info.notice}</p>}
      {info.session && <SessionProgressBar session={info.session} now={now} />}
    </div>
  );
}

function SessionProgressBar({
  session,
  now,
}: {
  session: DietSession;
  now: Date;
}) {
  const { percentage, daysLeft } = calculateSessionProgress(session, now);

  return (
    <div className="-mt-1.5 flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-[13px] font-bold text-mirai-text-secondary">
          会期の進行
        </span>
        <span className="flex items-baseline gap-1 whitespace-nowrap">
          <span className="text-[13px] font-bold text-mirai-text-secondary">
            閉会予定まで
          </span>
          {/* 残り日数だけ色を変える。会期の進行のうち一番見たい数字。 */}
          <span className="font-lexend text-[28px] font-bold leading-none text-primary-accent">
            {daysLeft}
          </span>
          <span className="text-[13px] font-bold text-primary-accent">日</span>
        </span>
      </div>

      {/*
        残り日数は上の行に文字で出しているので、バー自体は割合だけを伝える。
      */}
      <Progress
        value={percentage}
        aria-label="会期の進行"
        className="h-2.5 bg-white/75 [&>[data-slot=progress-indicator]]:bg-gradient-to-r [&>[data-slot=progress-indicator]]:from-primary-accent [&>[data-slot=progress-indicator]]:to-mirai-gradient-start"
      />

      {/* パーセンテージ単独だと目標額のように読まれるので、日付を両端に置く。 */}
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-xs font-bold text-mirai-text-secondary">
        <span className="whitespace-nowrap">
          {formatDateWithDots(session.start_date)} 会期初日
        </span>
        <span className="whitespace-nowrap">
          {formatDateWithDots(session.end_date)} 閉会予定
        </span>
      </div>
    </div>
  );
}
