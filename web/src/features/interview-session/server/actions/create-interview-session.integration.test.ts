import {
  adminClient,
  cleanupTestBill,
  cleanupTestDietSession,
  cleanupTestUser,
  createTestBill,
  createTestDietSession,
  createTestUser,
  type TestUser,
} from "@test-utils/utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { createInterviewSessionCore } from "../services/create-interview-session-core";
import type { GetUserFn } from "../utils/verify-session-ownership";

function createGetUser(userId: string): GetUserFn {
  return async () => ({
    data: { user: { id: userId } },
    error: null,
  });
}

const getUnauthenticatedUser: GetUserFn = async () => ({
  data: { user: null },
  error: new Error("Not authenticated"),
});

describe("createInterviewSession 統合テスト", () => {
  let testUser: TestUser;
  let billId: string;
  let configId: string;
  let councilSessionId: string;

  beforeEach(async () => {
    testUser = await createTestUser();

    const bill = await createTestBill();
    billId = bill.id;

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

    const { data: config, error: configError } = await adminClient
      .from("interview_configs")
      .insert({
        bill_id: billId,
        status: "public",
        name: `テスト設定 ${Date.now()}`,
      })
      .select()
      .single();
    if (configError || !config) {
      throw new Error(`interview_config 作成失敗: ${configError?.message}`);
    }
    configId = config.id;
  });

  afterEach(async () => {
    await cleanupTestBill(billId); // CASCADE で interview_configs, interview_sessions も削除
    if (councilSessionId) {
      await cleanupTestDietSession(councilSessionId);
    }
    await cleanupTestUser(testUser.id);
  });

  it("認証済みユーザーが新しいインタビューセッションを作成できる", async () => {
    const session = await createInterviewSessionCore({
      interviewConfigId: configId,
      deps: { getUser: createGetUser(testUser.id) },
    });

    expect(session).toBeDefined();
    expect(session.interview_config_id).toBe(configId);
    expect(session.user_id).toBe(testUser.id);
    expect(session.started_at).toBeTruthy();
    expect(session.completed_at).toBeNull();
    expect(session.archived_at).toBeNull();

    // DB にセッションが保存されていることを確認
    const { data: dbSession } = await adminClient
      .from("interview_sessions")
      .select("*")
      .eq("id", session.id)
      .single();

    expect(dbSession).toBeTruthy();
    expect(dbSession?.user_id).toBe(testUser.id);
    expect(dbSession?.interview_config_id).toBe(configId);
  });

  it.each([
    ["サンプル議案", { is_sample: true }],
    ["下書き議案", { publish_status: "draft" as const }],
  ])("%sのセッション作成を拒否する", async (_, update) => {
    const { error } = await adminClient
      .from("bills")
      .update(update)
      .eq("id", billId);

    expect(error).toBeNull();

    await expect(
      createInterviewSessionCore({
        interviewConfigId: configId,
        deps: { getUser: createGetUser(testUser.id) },
      })
    ).rejects.toThrow("Interview config is not available");

    const { count, error: countError } = await adminClient
      .from("interview_sessions")
      .select("id", { count: "exact", head: true })
      .eq("interview_config_id", configId);

    expect(countError).toBeNull();
    expect(count).toBe(0);
  });

  it.each([
    ["非公開設定", { status: "closed" as const }],
    ["削除済み設定", { deleted_at: new Date().toISOString() }],
  ])("%sのセッション作成を拒否する", async (_, update) => {
    const { error } = await adminClient
      .from("interview_configs")
      .update(update)
      .eq("id", configId);

    expect(error).toBeNull();

    await expect(
      createInterviewSessionCore({
        interviewConfigId: configId,
        deps: { getUser: createGetUser(testUser.id) },
      })
    ).rejects.toThrow("Interview config is not available");
  });

  it("不正なプレビュートークンを拒否する", async () => {
    await expect(
      createInterviewSessionCore({
        billId,
        interviewConfigId: configId,
        previewToken: "invalid-preview-token",
        deps: { getUser: createGetUser(testUser.id) },
      })
    ).rejects.toThrow("Invalid preview token");
  });

  it("議案IDとインタビュー設定の不一致を拒否する", async () => {
    await expect(
      createInterviewSessionCore({
        billId: "00000000-0000-0000-0000-000000000000",
        interviewConfigId: configId,
        deps: { getUser: createGetUser(testUser.id) },
      })
    ).rejects.toThrow("Interview config is not available");
  });

  it.each([
    ["正当なトークン", 60000, false, true],
    ["有効期限切れ", -60000, false, false],
    ["異なる議案ID", 60000, true, false],
  ] as const)("%sのプレビューアクセスを検証する", async (_, offset, wrongBill, allowed) => {
    const { error: billError } = await adminClient
      .from("bills")
      .update({ publish_status: "draft" })
      .eq("id", billId);

    expect(billError).toBeNull();

    const token = crypto.randomUUID();

    const { error } = await adminClient.from("preview_tokens").insert({
      bill_id: billId,
      token,
      expires_at: new Date(Date.now() + offset).toISOString(),
    });

    expect(error).toBeNull();

    const request = {
      billId: wrongBill ? "00000000-0000-0000-0000-000000000000" : billId,
      interviewConfigId: configId,
      previewToken: token,
      deps: { getUser: createGetUser(testUser.id) },
    };

    if (allowed) {
      const session = await createInterviewSessionCore(request);
      expect(session.interview_config_id).toBe(configId);
    } else {
      await expect(createInterviewSessionCore(request)).rejects.toThrow(
        "Invalid preview token"
      );

      const { count, error: countError } = await adminClient
        .from("interview_sessions")
        .select("id", { count: "exact", head: true })
        .eq("interview_config_id", configId);

      expect(countError).toBeNull();
      expect(count).toBe(0);
    }
  });

  it("認証失敗時はエラーを throw する", async () => {
    await expect(
      createInterviewSessionCore({
        interviewConfigId: configId,
        deps: { getUser: getUnauthenticatedUser },
      })
    ).rejects.toThrow("Failed to get user");
  });
});
