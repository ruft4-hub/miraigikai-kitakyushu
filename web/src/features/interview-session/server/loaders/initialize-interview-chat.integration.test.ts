import {
  adminClient,
  cleanupTestBill,
  cleanupTestDietSession,
  cleanupTestUser,
  createTestDietSession,
  createTestInterviewData,
  createTestInterviewMessages,
  createTestUser,
  type TestUser,
} from "@test-utils/utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createGenerateMock } from "@/test-utils/mock-language-model";
import type { GetUserFn } from "../utils/verify-session-ownership";
import { initializeInterviewChat } from "./initialize-interview-chat";

const policy = vi.hoisted(() => ({ exerciseSessionFlow: false }));

vi.mock("@/lib/ai/paid-ai-enabled", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/lib/ai/paid-ai-enabled")>();
  return {
    get PAID_AI_ENABLED() {
      return policy.exerciseSessionFlow || actual.PAID_AI_ENABLED;
    },
  };
});

function createGetUser(userId: string): GetUserFn {
  return async () => ({
    data: { user: { id: userId } },
    error: null,
  });
}

// interviewChatTextSchema に準拠したモックレスポンス
// LLMのレスポンスはtopic_title: nullだが、overrideInitialTopicTitleにより「はじめに」に上書きされる
const llmResponse = JSON.stringify({
  text: "こんにちは！テストインタビューを始めましょう。最初の質問です。",
  quick_replies: ["はい", "いいえ"],
  question_id: null,
  topic_title: null,
  next_stage: "chat",
});
const expectedResponse = JSON.stringify({
  text: "こんにちは！テストインタビューを始めましょう。最初の質問です。",
  quick_replies: ["はい", "いいえ"],
  question_id: null,
  topic_title: "はじめに",
  next_stage: "chat",
});

it("北九州市版ではAI停止時に利用者取得前に拒否する", async () => {
  const getUser = vi.fn(createGetUser("test-user"));

  await expect(
    initializeInterviewChat("test-bill", "test-config", { getUser })
  ).rejects.toThrow("AI機能は現在無効です。");
  expect(getUser).not.toHaveBeenCalled();
});

describe("initializeInterviewChat セッション処理（ポリシーとモデルをモック）", () => {
  let testUser: TestUser;
  let sessionId: string;
  let billId: string;
  let interviewConfigId: string;
  let councilSessionId: string;

  beforeEach(async () => {
    policy.exerciseSessionFlow = true;
    testUser = await createTestUser();
    const data = await createTestInterviewData(testUser.id);
    sessionId = data.session.id;
    billId = data.bill.id;
    interviewConfigId = data.config.id;

    const councilSession = await createTestDietSession();
    councilSessionId = councilSession.id;

    const { error: councilError } = await adminClient
      .from("diet_sessions")
      .update({
        is_sample: false,
        session_type: "regular",
        source_url: "https://" + "example.com/test-session",
      })
      .eq("id", councilSessionId);

    if (councilError) throw councilError;

    const { error: billError } = await adminClient
      .from("bills")
      .update({
        is_sample: false,
        publish_status: "published",
        originating_house: null,
        proposal_type: "mayor",
        bill_number: "TEST-001",
        proposer: "検証用提出者",
        source_url: "https://" + "example.com/test-bill",
        diet_session_id: councilSessionId,
      })
      .eq("id", billId);

    if (billError) throw billError;
  });

  afterEach(async () => {
    policy.exerciseSessionFlow = false;
    await cleanupTestBill(billId);
    if (councilSessionId) {
      await cleanupTestDietSession(councilSessionId);
    }

    await cleanupTestUser(testUser.id);
  });

  it.each([
    ["サンプル議案", { is_sample: true }],
    ["下書き議案", { publish_status: "draft" as const }],
  ])("%sの既存セッションの読み込みを拒否する", async (_, update) => {
    await createTestInterviewMessages(sessionId, 2);

    const { error } = await adminClient
      .from("bills")
      .update(update)
      .eq("id", billId);

    expect(error).toBeNull();

    await expect(
      initializeInterviewChat(billId, interviewConfigId, {
        getUser: createGetUser(testUser.id),
        model: createGenerateMock(llmResponse),
      })
    ).rejects.toThrow("Interview config is not available");
  });

  it("既存セッションとメッセージをそのまま返す", async () => {
    // メッセージを事前に作成してLLM呼び出しを回避する
    await createTestInterviewMessages(sessionId, 2);

    const result = await initializeInterviewChat(billId, interviewConfigId, {
      getUser: createGetUser(testUser.id),
      model: createGenerateMock(llmResponse),
    });

    expect(result.session.id).toBe(sessionId);
    expect(result.session.interview_config_id).toBe(interviewConfigId);
    expect(result.messages).toHaveLength(2);
    expect(result.messages[0].interview_session_id).toBe(sessionId);
  });

  it("セッションが存在しない場合は新しいセッションを作成する", async () => {
    const mockModel = createGenerateMock(llmResponse);

    // 既存セッションをアーカイブして「セッションなし」の状態にする
    await adminClient
      .from("interview_sessions")
      .update({ archived_at: new Date().toISOString() })
      .eq("id", sessionId);

    const result = await initializeInterviewChat(billId, interviewConfigId, {
      getUser: createGetUser(testUser.id),
      model: mockModel,
    });

    // 新しいセッションが作成されていること
    expect(result.session.id).not.toBe(sessionId);
    expect(result.session.interview_config_id).toBe(interviewConfigId);
    expect(result.session.user_id).toBe(testUser.id);
    // MockModelが生成した初期質問メッセージが含まれること
    expect(result.messages).toHaveLength(1);
    expect(result.messages[0].role).toBe("assistant");
    expect(result.messages[0].content).toBe(expectedResponse);
  });
});
