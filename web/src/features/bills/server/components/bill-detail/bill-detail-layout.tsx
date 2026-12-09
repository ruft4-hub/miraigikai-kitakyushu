import { Container } from "@/components/layouts/container";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { BillDetailClient } from "../../../client/components/bill-detail/bill-detail-client";
import { BillDisclaimer } from "../../../client/components/bill-detail/bill-disclaimer";
import { BillStatusProgress } from "../../../client/components/bill-detail/bill-status-progress";
import type { BillWithContent } from "../../../shared/types";
import { getBillDetailClientProps } from "../../../shared/utils/get-bill-detail-client-props";
import { BillShareButtons } from "../share/bill-share-buttons";
import { BillContent } from "./bill-content";
import { BillDecisionInfo } from "./bill-decision-info";
import { BillDetailHeader } from "./bill-detail-header";
import { BillOfficialInfo } from "./bill-official-info";
import { LocalCouncilVotes } from "./local-council-votes";

interface BillDetailLayoutProps {
  bill: BillWithContent;
  currentDifficulty: DifficultyLevelEnum;
  localVoteSymbols?: unknown;
}

export async function BillDetailLayout({
  bill,
  currentDifficulty,
  localVoteSymbols,
}: BillDetailLayoutProps) {
  return (
    <div className="container mx-auto pb-8 max-w-4xl">
      {/*
        テキスト選択機能とチャット連携の実装パターン:
        - BillContentはServer Componentのまま保持（SSRによる高速な初期レンダリング）
        - BillDetailClientでクライアントサイド機能（テキスト選択、チャット連携）を提供
        - このパターンによりSSRを保持しつつインタラクティブ機能を実装
      */}
      <BillDetailClient
        {...getBillDetailClientProps(bill, currentDifficulty)}
        hasInterviewConfig={false}
      >
        <BillDetailHeader
          bill={bill}
          hasInterviewConfig={false}
          opinionCount={0}
          topicCount={0}
        />
        <Container>
          {bill.is_sample && (
            <p className="mt-4 text-sm text-mirai-text-secondary">
              この議案は開発用のサンプルデータです。北九州市議会の実際の議案ではありません。
            </p>
          )}

          <BillOfficialInfo bill={bill} />
          {/* 議案ステータス進捗 */}
          <div className="my-8">
            <BillStatusProgress
              status={bill.status}
              statusNote={bill.status_note}
            />
            {bill.status === "decided" && (
              <BillDecisionInfo
                decisionResult={bill.decision_result}
                decisionDate={bill.decision_date}
              />
            )}
          </div>

          {!bill.is_sample && localVoteSymbols != null && (
            <LocalCouncilVotes
              voteSymbols={localVoteSymbols}
              resultSourceUrl={bill.result_source_url}
            />
          )}

          <BillContent bill={bill} />
        </Container>
      </BillDetailClient>

      <Container>
        {/* シェアボタン */}
        <div className="my-8">
          <BillShareButtons bill={bill} />
        </div>

        {/* データの出典と免責事項 */}
        <div className="my-8">
          <BillDisclaimer />
        </div>
      </Container>
    </div>
  );
}
