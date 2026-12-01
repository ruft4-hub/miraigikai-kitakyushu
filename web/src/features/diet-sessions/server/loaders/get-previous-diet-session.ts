import { unstable_cache } from "next/cache";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import { getJapanTime } from "@/lib/utils/date";
import type { DietSession } from "../../shared/types";
import { findPreviousDietSession } from "../repositories/diet-session-repository";
import { getActiveDietSession } from "./get-active-diet-session";
import { getLatestClosedDietSession } from "./get-latest-closed-diet-session";

/**
 * 前回の市議会会期を取得する。
 * アクティブな会期がない場合は直近の閉会済み会期を返す。
 */
export async function getPreviousDietSession(): Promise<DietSession | null> {
  const activeSession = await getActiveDietSession();

  // 閉会中も直近の閉会済み会期を取得する。
  if (!activeSession) {
    return getLatestClosedDietSession(getJapanTime());
  }

  return _getCachedPreviousDietSession(activeSession.start_date);
}

const _getCachedPreviousDietSession = unstable_cache(
  async (activeStartDate: string): Promise<DietSession | null> => {
    return findPreviousDietSession(activeStartDate);
  },
  [
    "get-previous-diet-session",
    "local-council-v1",
    getVisibleSampleFlags().join(","),
  ],
  {
    revalidate: 3600, // 1時間
    tags: [CACHE_TAGS.DIET_SESSIONS],
  }
);
