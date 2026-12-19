import { ExternalLink } from "lucide-react";
import type { SessionBillCard } from "@/features/bills/shared/types";
import { additionalSessionType } from "@/features/diet-sessions/shared/utils/session-type-label";
import type { DietSession } from "../../shared/types";
import { formatSessionPeriod } from "../../shared/utils/format-session-period";
import { BillListWithStatusFilter } from "./bill-list-with-status-filter";

type Props = {
  session: DietSession;
  bills: SessionBillCard[];
};

export function DietSessionBillList({ session, bills }: Props) {
  const sourceUrl = (() => {
    const value = session.source_url?.trim();
    if (!value) return null;

    try {
      const url = new URL(value);
      if (
        ["http:", "https:"].includes(url.protocol) &&
        !url.username &&
        !url.password
      ) {
        return url.href;
      }
    } catch {
      return null;
    }

    return null;
  })();

  const typeLabel = additionalSessionType(session);
  const sessionDescription = formatSessionPeriod(
    session.start_date,
    session.end_date
  );

  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-2xl font-bold text-primary-accent">過去の議案</h1>
      <div className="flex flex-col gap-1">
        <h2 className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-xl font-bold leading-snug text-black">
          <span>{session.name}</span>
          <span className="shrink-0 whitespace-nowrap text-base">
            掲載{bills.length}件
          </span>
        </h2>
        <p className="text-xs font-medium text-mirai-text">
          {sessionDescription}
        </p>
        {typeLabel && (
          <p className="text-sm font-medium text-mirai-text">
            会期区分：{typeLabel}
          </p>
        )}
        {session.is_sample && (
          <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
            この会期はサンプルデータです。北九州市議会の実際の会期情報ではありません。
          </p>
        )}
      </div>

      {/* フィルター付き議案リスト */}
      {bills.length === 0 ? (
        <p className="text-center py-12 text-muted-foreground">
          この会期の掲載議案はまだありません
        </p>
      ) : (
        <BillListWithStatusFilter bills={bills} />
      )}

      {/* 公式情報源リンク */}
      {sourceUrl && (
        <div className="flex items-center gap-1 text-[13px] font-medium text-mirai-text">
          <a
            href={sourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 underline"
          >
            {session.is_sample ? "参考リンク（サンプル）" : "公式会期情報へ"}
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      )}
    </div>
  );
}
