import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { PAID_AI_ENABLED } from "@/lib/ai/paid-ai-enabled";
import type { BillChatContext, BillWithContent } from "../types";

export function getBillDetailClientProps(
  bill: BillWithContent,
  currentDifficulty: DifficultyLevelEnum
): {
  currentDifficulty: DifficultyLevelEnum;
  isDifficultyFallback: boolean;
  chatContext?: BillChatContext;
} {
  const billContent = bill.bill_content;
  return {
    currentDifficulty,
    isDifficultyFallback:
      currentDifficulty === "hard" &&
      billContent?.difficulty_level === "normal",
    ...(PAID_AI_ENABLED && {
      chatContext: {
        id: bill.id,
        name: bill.name,
        bill_content: billContent ? { title: billContent.title } : undefined,
      },
    }),
  };
}
