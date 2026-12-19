import "server-only";
import { createAdminClient } from "@mirai-gikai/supabase";
import { unstable_cache } from "next/cache";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { CACHE_TAGS } from "@/lib/cache-tags";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";

const load = unstable_cache(
  async (sessionId: string, level: DifficultyLevelEnum) => {
    const { data, error } = await createAdminClient()
      .from("bills")
      .select(
        "id,bill_number,name,is_featured,status,decision_result,decision_date,submitted_date,bill_contents!inner(title,summary),bills_tags(tags(id,featured_priority))"
      )
      .eq("diet_session_id", sessionId)
      .eq("publish_status", "published")
      .in("is_sample", getVisibleSampleFlags())
      .eq("bill_contents.difficulty_level", level)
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
  ["council-cards-v1", getVisibleSampleFlags().join(",")],
  { revalidate: 600, tags: [CACHE_TAGS.BILLS] }
);

export type CouncilCard = Awaited<ReturnType<typeof load>>[number];
export async function getCouncilCards(
  sessionId: string,
  level: DifficultyLevelEnum
) {
  try {
    return await load(sessionId, level);
  } catch {
    console.error("Failed to load council cards");
    return null;
  }
}
