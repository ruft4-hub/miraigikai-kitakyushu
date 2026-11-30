"use server";

import { revalidatePath } from "next/cache";
import { requireAdmin } from "@/features/auth/server/lib/auth-server";
import { BillPublicationValidationError } from "@/features/bills-edit/shared/utils/map-bill-db-error";
import {
  invalidateWebCache,
  WEB_CACHE_TAGS,
} from "@/lib/utils/cache-invalidation";
import type { BillPublishStatus } from "../../shared/types";
import { updateBillPublishStatus } from "../repositories/bill-repository";

interface UpdatePublishStatusResult {
  success: boolean;
  error?: string;
}

// フォームアクション用のラッパー関数
export async function updatePublishStatusAction(formData: FormData) {
  await requireAdmin();

  const billId = formData.get("billId");
  const newStatus = formData.get("newStatus");

  if (
    typeof billId !== "string" ||
    !billId ||
    (newStatus !== "draft" &&
      newStatus !== "published" &&
      newStatus !== "coming_soon")
  ) {
    return { success: false, error: "公開ステータスの指定が不正です" };
  }

  const result = await _updateBillPublishStatus(billId, newStatus);

  if (result.success) {
    revalidatePath("/bills");
  }

  return result;
}

async function _updateBillPublishStatus(
  billId: string,
  publishStatus: BillPublishStatus
): Promise<UpdatePublishStatusResult> {
  try {
    await updateBillPublishStatus(billId, publishStatus);

    // web側のキャッシュを無効化
    await invalidateWebCache([WEB_CACHE_TAGS.BILLS]);

    return { success: true };
  } catch (error) {
    console.error("Error updating publish status:", error);
    return {
      success: false,
      error:
        error instanceof BillPublicationValidationError
          ? error.message
          : "ステータスの更新に失敗しました",
    };
  }
}
