import "server-only";
import { createAdminClient } from "@mirai-gikai/supabase";
import { unstable_cache } from "next/cache";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { CACHE_TAGS } from "@/lib/cache-tags";

const load = unstable_cache(
  async (sessionId: string | string[], level: DifficultyLevelEnum) => {
    const query = createAdminClient()
      .from("bills")
      .select(
        "id,bill_number,name,is_featured,status,decision_result,decision_date,submitted_date,bill_contents!inner(title,summary),bills_tags(tags(id,featured_priority))"
      )
      .eq("publish_status", "published")
      .in("is_sample", [false])
      .eq("bill_contents.difficulty_level", level);
    // 過去分は指定会期の注目議案だけを取得する。
    const scoped =
      typeof sessionId === "string"
        ? query.eq("diet_session_id", sessionId)
        : query.in("diet_session_id", sessionId).eq("is_featured", true);
    const { data, error } = await scoped
      .order("submitted_date", { ascending: false, nullsFirst: false })
      .order("id");
    if (error) throw error;
    return data.map((row) => {
      const content = row.bill_contents[0];
      const decided = row.status === "decided";
      return {
        id: row.id,
        number: row.bill_number,
        title: content?.title || row.name,
        summary: content?.summary,
        featured: row.is_featured,
        result: decided ? row.decision_result : null,
        decided,
        decisionDate: decided ? row.decision_date : null,
        submitted: row.submitted_date,
        tagIds: row.bills_tags.flatMap(({ tags }) =>
          tags && tags.featured_priority !== null ? [tags.id] : []
        ),
      };
    });
  },
  ["council-cards-v2"],
  { revalidate: 600, tags: [CACHE_TAGS.BILLS] }
);

export type CouncilCard = Awaited<ReturnType<typeof load>>[number];
export async function getCouncilCards(
  sessionId: string | string[],
  level: DifficultyLevelEnum
) {
  try {
    return await load(sessionId, level);
  } catch {
    console.error("Failed to load council cards");
    return null;
  }
}
