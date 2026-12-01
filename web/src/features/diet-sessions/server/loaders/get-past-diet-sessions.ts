import "server-only";

import { unstable_cache } from "next/cache";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import { getJapanTime } from "@/lib/utils/date";
import type { SluggedDietSession } from "../../shared/types";
import { findDietSessionsBefore } from "../repositories/diet-session-repository";
import { getActiveDietSession } from "./get-active-diet-session";

/**
 * アクティブな会期より前の会期を新しい順にすべて取得する。
 * アクティブな会期がない場合は閉会済みの会期を取得する。
 */
export async function getPastDietSessions(): Promise<SluggedDietSession[]> {
  const activeSession = await getActiveDietSession();
  try {
    if (activeSession) {
      return await _getCachedPastDietSessions(
        activeSession.start_date,
        "start_date"
      );
    }

    const date = getJapanTime();
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return await _getCachedPastDietSessions(
      `${year}-${month}-${day}`,
      "end_date"
    );
  } catch (error) {
    console.error(error);
    return [];
  }
}

const _getCachedPastDietSessions = unstable_cache(
  async (
    beforeDate: string,
    dateColumn: "start_date" | "end_date"
  ): Promise<SluggedDietSession[]> =>
    findDietSessionsBefore(beforeDate, dateColumn),
  [
    "get-past-diet-sessions",
    "local-council-v1",
    getVisibleSampleFlags().join(","),
  ],
  { revalidate: 3600, tags: [CACHE_TAGS.DIET_SESSIONS] }
);
