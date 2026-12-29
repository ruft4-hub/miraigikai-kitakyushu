import Image from "next/image";
import { Card } from "@/components/ui/card";
import { formatUiDate } from "@/lib/utils/date";
import type { SessionBillCard } from "../../../shared/types";
import { getArticleReviewState } from "../../../shared/utils/article-review-state";
import { ReviewCompleteBadge } from "../bill-detail/review-status-banner";
import { BillProposalTypeBadge } from "./bill-proposal-type-badge";
import { BillStatusBadge } from "./bill-status-badge";

interface CompactBillCardProps {
  bill: SessionBillCard;
  className?: string;
}

/**
 * コンパクトな水平レイアウトの議案カード
 * 過去会期セクションや過去会期の議案一覧ページで使用
 */
export function CompactBillCard({ bill, className }: CompactBillCardProps) {
  const displayTitle = bill.bill_content?.title || bill.name;

  return (
    <Card
      className={`border border-black shadow-none hover:bg-muted/50 transition-colors overflow-hidden ${className ?? ""}`}
    >
      <div className="flex">
        {/* コンテンツエリア */}
        <div className="flex-1 p-4 flex flex-col gap-2">
          <h3 className="font-bold text-[15px] leading-[1.6] line-clamp-2">
            {displayTitle}
            {getArticleReviewState(bill) === "reviewed" && (
              <>
                {" "}
                <ReviewCompleteBadge size={14} top="1px" />
              </>
            )}
          </h3>
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex gap-1.5">
              <BillStatusBadge status={bill.status} className="w-fit" />
              <BillProposalTypeBadge proposalType={bill.proposal_type} />
            </div>
            {bill.submitted_date && (
              <span className="whitespace-nowrap tabular-nums text-xs text-muted-foreground">
                {formatUiDate(bill.submitted_date)} 提出
              </span>
            )}
          </div>
        </div>

        {/* サムネイル画像 */}
        {bill.thumbnail_url && (
          <div className="relative w-24 h-16 flex-shrink-0 self-center mr-4 rounded-lg overflow-hidden">
            <Image
              src={bill.thumbnail_url}
              alt={bill.name}
              fill
              className="object-cover"
              sizes="96px"
            />
          </div>
        )}
      </div>
    </Card>
  );
}
