"use server";

import type { InterviewSession } from "../../shared/types";
import { createInterviewSessionCore } from "../services/create-interview-session-core";

export async function createInterviewSession({
  interviewConfigId,
  billId,
  previewToken,
}: {
  interviewConfigId: string;
  billId?: string;
  previewToken?: string;
}): Promise<InterviewSession> {
  return createInterviewSessionCore({
    interviewConfigId,
    billId,
    previewToken,
  });
}
