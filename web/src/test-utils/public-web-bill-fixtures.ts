import { createPublishedReportFixtures } from "@test-utils/published-report-fixtures";
import { adminClient, createTestBill } from "@test-utils/utils";
import { afterAll } from "vitest";

type BillOverrides = Pick<
  NonNullable<Parameters<typeof createTestBill>[0]>,
  | "name"
  | "publish_status"
  | "diet_session_id"
  | "is_featured"
  | "submitted_date"
  | "article_kind"
  | "is_review_completed"
>;

/** 公開議案の制約はSupabase統合テストと同じ合成データで満たす。 */
export function setupPublicWebBillFixtures() {
  const fixtures = createPublishedReportFixtures();
  const ids: string[] = [];
  afterAll(async () => {
    if (ids.length > 0) {
      const { error } = await adminClient.from("bills").delete().in("id", ids);
      if (error) throw error;
    }
    await fixtures.cleanupSessions();
  });

  return async (overrides: BillOverrides = {}) => {
    if (overrides.publish_status === "draft") {
      return createTestBill(overrides);
    }
    const bill = await fixtures.createBill();
    ids.push(bill.id);
    if (Object.keys(overrides).length === 0) return bill;
    const { data, error } = await adminClient
      .from("bills")
      .update(overrides)
      .eq("id", bill.id)
      .select()
      .single();
    if (error) throw error;
    return data;
  };
}
