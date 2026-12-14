import "server-only";

import { unstable_cache } from "next/cache";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import { countPublishedBillsByDietSession } from "../repositories/bill-repository";

/**
 * 会期ごとの公開議案数（キャッシュ付き）。
 * 前回の国会セクションと過去の会期一覧で同じキャッシュを共有する。
 * 取得に失敗したときは 0 を返す（失敗結果はキャッシュしない）。
 */
export async function getPublishedBillCount(
  dietSessionId: string,
  difficultyLevel: DifficultyLevelEnum
): Promise<number> {
  try {
    return await getCachedPublishedBillCount(dietSessionId, difficultyLevel);
  } catch (error) {
    console.error(error);
    return 0;
  }
}

export const getCachedPublishedBillCount = unstable_cache(
  async (
    dietSessionId: string,
    difficultyLevel: DifficultyLevelEnum
  ): Promise<number> =>
    countPublishedBillsByDietSession(dietSessionId, difficultyLevel),
  [
    "get-published-bill-count",
    "local-council-v1",
    getVisibleSampleFlags().join(","),
  ],
  { revalidate: 600, tags: [CACHE_TAGS.BILLS] }
);
