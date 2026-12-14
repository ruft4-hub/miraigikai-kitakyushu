import { randomUUID } from "node:crypto";
import { adminClient, createTestDietSession } from "./utils";

/** 公開レポートの検査専用の合成議案を作る。 */
export function createPublishedReportFixtures() {
  const sessionIds: string[] = [];

  return {
    async createBill() {
      const id = randomUUID();
      const session = await createTestDietSession({
        slug: `test-public-reports-${id}`,
        is_sample: false,
        session_type: "regular",
      });
      sessionIds.push(session.id);
      const { data, error } = await adminClient
        .from("bills")
        .insert({
          name: `公開レポートのテスト議案 ${id}`,
          bill_number: `TEST-${id}`,
          proposer: "テスト提出者",
          proposal_type: "mayor",
          source_url: "https://example.invalid/test-bill",
          originating_house: null,
          status: "introduced",
          publish_status: "published",
          is_sample: false,
          diet_session_id: session.id,
        })
        .select()
        .single();
      if (error) throw new Error(`公開テスト議案の作成失敗: ${error.message}`);
      return data;
    },

    async cleanupSessions() {
      if (sessionIds.length === 0) return;
      const { error } = await adminClient
        .from("diet_sessions")
        .delete()
        .in("id", sessionIds);
      if (error) throw new Error(`テスト会期の削除失敗: ${error.message}`);
      sessionIds.length = 0;
    },
  };
}
