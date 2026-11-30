import "server-only";
import { createAdminClient } from "@mirai-gikai/supabase";
import { validatePreviewToken } from "@/features/bills/server/loaders/validate-preview-token";

export async function requireInterviewAccess({
  interviewConfigId,
  billId,
  previewToken,
}: {
  interviewConfigId: string;
  billId?: string;
  previewToken?: string;
}) {
  const isPreview =
    typeof billId === "string" &&
    typeof previewToken === "string" &&
    previewToken.length > 0 &&
    (await validatePreviewToken(billId, previewToken));

  if (previewToken !== undefined && !isPreview) {
    throw new Error("Invalid preview token");
  }

  const supabase = createAdminClient();

  let query = supabase
    .from("interview_configs")
    .select("*, bills!inner(id)")
    .eq("id", interviewConfigId)
    .is("deleted_at", null);

  if (billId) {
    query = query.eq("bill_id", billId);
  }

  if (!isPreview) {
    query = query
      .eq("status", "public")
      .eq("bills.publish_status", "published")
      .eq("bills.is_sample", false);
  }

  const { data, error } = await query.maybeSingle();

  if (error || !data) {
    throw new Error("Interview config is not available");
  }

  const { bills: _bill, ...config } = data;

  return { config, isPreview };
}
