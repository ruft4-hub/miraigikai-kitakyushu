import {
  cleanupTestDietSession,
  createTestDietSession,
} from "@test-utils/utils";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/cache", () => ({
  unstable_cache: (fn: (...args: never[]) => unknown) => fn,
}));

vi.mock("@/lib/utils/date", () => ({
  getJapanTime: () => new Date(2042, 5, 1),
}));

const { getPreviousDietSession } = await import("./get-previous-diet-session");
const { getPastDietSessions } = await import("./get-past-diet-sessions");

describe("地方議会の過去会期取得 統合テスト", () => {
  const sessionIds: string[] = [];

  async function createSession(
    overrides: Parameters<typeof createTestDietSession>[0] = {}
  ) {
    const session = await createTestDietSession({
      is_sample: false,
      session_type: "regular",
      source_url: "https://example.com/test-session",
      slug: `test-session-${crypto.randomUUID()}`,
      ...overrides,
    });
    sessionIds.push(session.id);
    return session;
  }

  afterEach(async () => {
    for (const id of sessionIds) {
      await cleanupTestDietSession(id);
    }
    sessionIds.length = 0;
  });

  it("アクティブ会期がある場合は従来の取得条件を維持する", async () => {
    const older = await createSession({
      start_date: "2042-01-01",
      end_date: "2042-03-31",
    });

    const active = await createSession({
      start_date: "2042-06-01",
      end_date: "2042-06-30",
      is_active: true,
    });

    const previous = await getPreviousDietSession();
    expect(previous?.id).toBe(older.id);

    const past = await getPastDietSessions();
    const ids = past.map((session) => session.id);

    expect(ids).toContain(older.id);
    expect(ids).not.toContain(active.id);
  });

  it("アクティブ会期がなくても閉会済み実会期を取得する", async () => {
    const closed = await createSession({
      start_date: "2042-04-01",
      end_date: "2042-05-30",
    });

    const ongoing = await createSession({
      start_date: "2042-05-01",
      end_date: "2042-06-02",
    });

    const future = await createSession({
      start_date: "2042-07-01",
      end_date: "2042-07-31",
    });

    const sample = await createSession({
      start_date: "2042-04-01",
      end_date: "2042-05-31",
      is_sample: true,
    });

    const previous = await getPreviousDietSession();
    expect(previous?.id).toBe(closed.id);

    const past = await getPastDietSessions();
    const ids = past.map((session) => session.id);

    expect(ids).toContain(closed.id);
    expect(ids).not.toContain(ongoing.id);
    expect(ids).not.toContain(future.id);
    expect(ids).not.toContain(sample.id);
  });
});
