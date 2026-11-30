import "server-only";

import { getChatSupabaseUser } from "@/features/chat/server/utils/supabase-server";
import type { InterviewSession } from "../../shared/types";
import { createInterviewSessionRecord } from "../repositories/interview-session-repository";
import { requireInterviewAccess } from "../utils/require-interview-access";
import type { LoaderDeps } from "../utils/verify-session-ownership";

/**
 * インタビューセッション作成のコアロジック
 * テストからはDIで認証を差し替え可能
 */
export async function createInterviewSessionCore({
  interviewConfigId,
  billId,
  previewToken,
  deps,
}: {
  interviewConfigId: string;
  billId?: string;
  previewToken?: string;
  deps?: LoaderDeps;
}): Promise<InterviewSession> {
  const getUser = deps?.getUser ?? getChatSupabaseUser;
  const {
    data: { user },
    error: getUserError,
  } = await getUser();

  if (getUserError || !user) {
    throw new Error(
      `Failed to get user: ${getUserError?.message || "User not found"}`
    );
  }

  await requireInterviewAccess({
    interviewConfigId,
    billId,
    previewToken,
  });

  return await createInterviewSessionRecord({
    interviewConfigId,
    userId: user.id,
  });
}
