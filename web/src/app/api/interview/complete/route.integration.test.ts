import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { completeInterviewSession } from "@/features/interview-session/server/services/complete-interview-session";
import { POST } from "./route";

const policy = vi.hoisted(() => ({ exerciseValidation: false }));

vi.mock("@/lib/ai/paid-ai-enabled", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/lib/ai/paid-ai-enabled")>();
  return {
    get PAID_AI_ENABLED() {
      return policy.exerciseValidation || actual.PAID_AI_ENABLED;
    },
  };
});

vi.mock(
  "@/features/interview-session/server/services/complete-interview-session",
  () => ({
    completeInterviewSession: vi.fn(() => {
      throw new Error("These tests must not call report generation");
    }),
  })
);

function buildCompleteRequest(body: unknown): Request {
  return new Request("http://localhost/api/interview/complete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

it("北九州市版ではAI停止時に503を返し、レポート生成を呼ばない", async () => {
  const res = await POST(buildCompleteRequest({ sessionId: "test-session" }));

  expect(res.status).toBe(503);
  expect(await res.json()).toEqual({ error: "AI機能は現在無効です。" });
  expect(completeInterviewSession).not.toHaveBeenCalled();
});

describe("POST /api/interview/complete の入力・認可（ポリシーのみモック）", () => {
  beforeEach(() => {
    policy.exerciseValidation = true;
  });
  afterEach(() => {
    policy.exerciseValidation = false;
    expect(completeInterviewSession).not.toHaveBeenCalled();
  });

  it("sessionId がない場合は400を返す", async () => {
    const res = await POST(buildCompleteRequest({ isPublic: true }));

    expect(res.status).toBe(400);
    expect(await res.json()).toEqual({ error: "Missing sessionId" });
  });

  it("isPublic が boolean 以外の場合は400を返す", async () => {
    const res = await POST(
      buildCompleteRequest({ sessionId: "session-1", isPublic: "true" })
    );

    expect(res.status).toBe(400);
    expect(await res.json()).toEqual({ error: "Invalid isPublic value" });
  });

  it("isDataReuseConsented が boolean 以外の場合は400を返す", async () => {
    const res = await POST(
      buildCompleteRequest({
        sessionId: "session-1",
        isPublic: true,
        isDataReuseConsented: "yes",
      })
    );

    expect(res.status).toBe(400);
    expect(await res.json()).toEqual({
      error: "Invalid isDataReuseConsented value",
    });
  });

  it("未認証の場合は403を返す", async () => {
    const res = await POST(
      buildCompleteRequest({
        sessionId: "00000000-0000-0000-0000-000000000000",
        isPublic: true,
        isDataReuseConsented: true,
      })
    );

    expect(res.status).toBe(403);
  });
});
