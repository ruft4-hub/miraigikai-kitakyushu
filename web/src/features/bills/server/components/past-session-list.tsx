import { ChevronRight } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { formatSessionPeriod } from "@/features/diet-sessions/shared/utils/format-session-period";
import { additionalSessionType } from "@/features/diet-sessions/shared/utils/session-type-label";
import { routes } from "@/lib/routes";
import type { getSessionDirectory } from "../loaders/get-session-directory";

interface PastSessionListProps {
  heading?: string;
  sessions: Awaited<ReturnType<typeof getSessionDirectory>>;
}

export function PastSessionList({
  sessions,
  heading = "会期から議案を探す",
}: PastSessionListProps) {
  return (
    <section className="flex flex-col gap-4 not-first:border-t not-first:border-gray-300 not-first:pt-8">
      <div className="flex flex-col gap-1.5">
        <h2 className="text-[22px] font-bold leading-[1.48] text-black">
          {heading}
        </h2>
        <p className="text-xs font-medium text-mirai-text">
          会期ごとの掲載議案をまとめて見られます
        </p>
      </div>

      {!sessions ? (
        <p>会期一覧を読み込めませんでした。時間をおいて再度ご確認ください。</p>
      ) : sessions.length === 0 ? (
        <p>現在、表示できる会期はありません。</p>
      ) : (
        <ul className="flex flex-col divide-y-[0.5px] divide-mirai-border overflow-hidden rounded-2xl border-[0.5px] border-mirai-text-placeholder bg-white">
          {sessions.map(({ session, billCount }) => {
            const typeLabel = additionalSessionType(session);
            return (
              <li key={session.id}>
                <Link
                  href={routes.kokkaiSessionBills(session.slug) as Route}
                  className="flex items-center gap-3 px-4 py-3.5 text-mirai-text transition-colors hover:bg-muted/50"
                >
                  <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                    <span className="text-[15px] font-bold leading-normal">
                      {session.name}
                    </span>
                    {typeLabel && (
                      <span className="text-xs font-medium text-mirai-text-muted">
                        {typeLabel}
                      </span>
                    )}
                    {session.is_sample && (
                      <span className="text-xs font-medium text-amber-700">
                        サンプルデータ
                      </span>
                    )}
                    <span className="text-xs font-medium text-mirai-text-muted">
                      {formatSessionPeriod(
                        session.start_date,
                        session.end_date
                      )}
                    </span>
                  </div>
                  <span className="shrink-0 text-[13px] font-bold text-mirai-text-secondary">
                    掲載{billCount}件
                  </span>
                  <ChevronRight className="h-[18px] w-[18px] shrink-0 text-gray-600" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
