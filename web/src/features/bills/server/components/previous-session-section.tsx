import { ChevronRight } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import type { DietSession } from "@/features/diet-sessions/shared/types";
import { routes } from "@/lib/routes";
import { CompactBillCard } from "../../client/components/bill-list/compact-bill-card";
import type { BillWithContent } from "../../shared/types";

interface PreviousSessionSectionProps {
  session: DietSession;
  bills: BillWithContent[];
  totalBillCount: number;
}

const VISIBLE_BILLS = 5;

export function PreviousSessionSection({
  session,
  bills,
  totalBillCount,
}: PreviousSessionSectionProps) {
  const visibleBills = bills.slice(0, VISIBLE_BILLS);
  const showMoreButton = totalBillCount > visibleBills.length;

  // slugがない場合はセクションを表示しない
  if (!session.slug || bills.length === 0) {
    return null;
  }

  const sessionBillsUrl = routes.kokkaiSessionBills(session.slug);
  return (
    <section className="flex flex-col gap-5">
      <h2 className="text-2xl font-bold text-primary-accent">過去の議案</h2>
      <div>
        <Link href={sessionBillsUrl as Route} className="group">
          <h3 className="flex items-center gap-2 text-lg font-bold text-black">
            <span>{session.name}</span>
            <span className="shrink-0 whitespace-nowrap text-base">
              掲載{totalBillCount}件
            </span>
            <ChevronRight className="h-6 w-6 text-gray-600 group-hover:translate-x-0.5 transition-transform" />
          </h3>
        </Link>
      </div>

      {/* 議案カードリスト */}
      <div className="relative flex flex-col gap-3">
        {visibleBills.map((bill) => (
          <Link key={bill.id} href={routes.billDetail(bill.id) as Route}>
            <CompactBillCard bill={bill} />
          </Link>
        ))}

        {/* もっと読むリンク（グラデーションオーバーレイ付き） */}
        {showMoreButton && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[118px] bg-mirai-white-fade rounded-b-xl">
            <div className="absolute inset-x-0 bottom-6 flex justify-center pointer-events-auto">
              <Button
                variant="outline"
                size="lg"
                asChild
                className="w-[214px] h-12 text-base font-bold border-mirai-text rounded-full hover:bg-gray-50 bg-white"
              >
                <Link href={sessionBillsUrl as Route}>もっと読む</Link>
              </Button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
