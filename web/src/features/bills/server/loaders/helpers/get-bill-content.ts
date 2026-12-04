import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { findBillContentByDifficulty } from "../../repositories/bill-repository";

/**
 * 指定された難易度の議案コンテンツを取得
 * @param billId 議案ID
 * @param difficultyLevel 難易度レベル
 */
export async function getBillContentWithDifficulty(
  billId: string,
  difficultyLevel: DifficultyLevelEnum
) {
  const content = await findBillContentByDifficulty(
    billId,
    difficultyLevel
  );

  if (content || difficultyLevel !== "hard") {
    return content;
  }

  // 詳細版が未作成の場合は通常版を取得する
  return findBillContentByDifficulty(billId, "normal");
}
