import "server-only";
import { unstable_cache } from "next/cache";
import { getDifficultyLevel } from "@/features/bill-difficulty/server/loaders/get-difficulty-level";
import { findLinkableDietSessions } from "@/features/diet-sessions/server/repositories/diet-session-repository";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import { getCachedPublishedBillCount } from "./get-published-bill-count";

const getSessions = unstable_cache(
  findLinkableDietSessions,
  ["linkable-diet-sessions", getVisibleSampleFlags().join(",")],
  { revalidate: 3600, tags: [CACHE_TAGS.DIET_SESSIONS] }
);

export async function getSessionDirectory() {
  const level = await getDifficultyLevel();
  try {
    const sessions = await getSessions();
    const entries = await Promise.all(
      sessions.map(async (session) => ({
        session,
        billCount: await getCachedPublishedBillCount(session.id, level),
      }))
    );
    return entries.filter(({ billCount }) => billCount > 0);
  } catch (error) {
    console.error("Failed to load session directory", error);
    return null;
  }
}
