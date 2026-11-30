type DbError = {
  code: string;
  message: string;
};

type BillOperation = "create" | "update";

const CHECK_VIOLATION = "23514";
const AI_GENERATED_REVIEW_CONSTRAINT = "chk_ai_generated_not_review_completed";

export class BillPublicationValidationError extends Error {}

export function getBillConstraintErrorMessage(error: DbError): string | null {
  if (
    error.code === CHECK_VIOLATION &&
    error.message.includes(AI_GENERATED_REVIEW_CONSTRAINT)
  ) {
    return "AI自動生成版の記事はレビュー完了にできません。レビュー完了にする場合は、記事の種別を通常版に変更してください";
  }
  if (error.code === CHECK_VIOLATION) {
    if (error.message.includes("chk_local_bill_publication_metadata")) {
      return "公開するには、議案番号・提出者名・公式情報源URL・会期を設定してください。";
    }

    if (error.message.includes("chk_local_bill_council_structure")) {
      return "提出院を未設定にし、地方議会向けの審議ステータス・提出区分を選択してください。";
    }

    if (error.message.includes("chk_local_bill_decision_metadata")) {
      return "議決済みの議案には、議決日・議決結果・議決情報源URLを設定してください。";
    }
  }

  if (
    error.code === "23503" &&
    error.message.includes("fk_local_bill_publication_session")
  ) {
    return "実際の議案を公開するには、実データの会期を選択してください。";
  }

  return null;
}

export function mapBillDbError(
  error: DbError,
  operation: BillOperation
): string {
  return (
    getBillConstraintErrorMessage(error) ??
    `Failed to ${operation} bill: ${error.message}`
  );
}
