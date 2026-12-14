import "server-only";
import { unstable_cache } from "next/cache";
import { getDifficultyLevel } from "@/features/bill-difficulty/server/loaders/get-difficulty-level";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import type { SessionBillCard } from "../../shared/types";
import { toSessionBillCard } from "../../shared/utils/to-session-bill-card";
import { findPublishedBillsByDietSession } from "../repositories/bill-repository";

/**
 * 国会会期IDに紐づく議案一覧を取得
 */
export async function getBillsByDietSession(
  dietSessionId: string
): Promise<SessionBillCard[]> {
  const difficultyLevel = await getDifficultyLevel();
  return _getCachedBillsByDietSession(dietSessionId, difficultyLevel);
}

const _getCachedBillsByDietSession = unstable_cache(
  async (
    dietSessionId: string,
    difficultyLevel: DifficultyLevelEnum
  ): Promise<SessionBillCard[]> => {
    const data = await findPublishedBillsByDietSession(
      dietSessionId,
      difficultyLevel
    );

    return data.map(toSessionBillCard);
  },
  [
    "get-bills-by-diet-session",
    "session-card-v2",
    getVisibleSampleFlags().join(","),
  ],
  {
    revalidate: 600, // 10分
    tags: [CACHE_TAGS.BILLS],
  }
);
