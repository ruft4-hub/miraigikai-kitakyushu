import { unstable_cache } from "next/cache";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import type { DietSession } from "../../shared/types";
import { findPreviousDietSession } from "../repositories/diet-session-repository";
import { getActiveDietSession } from "./get-active-diet-session";

/**
 * 前回の国会会期を取得
 * アクティブなセッションより古いセッションを返す
 * アクティブなセッションがない場合、または古いセッションがない場合はnullを返す
 */
export async function getPreviousDietSession(): Promise<DietSession | null> {
  const activeSession = await getActiveDietSession();

  // アクティブなセッションがない場合はnullを返す
  if (!activeSession) {
    return null;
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
