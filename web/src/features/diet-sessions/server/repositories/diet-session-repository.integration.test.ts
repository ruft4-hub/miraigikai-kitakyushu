import {
  cleanupTestDietSession,
  createTestDietSession,
} from "@test-utils/utils";
import { afterEach, describe, expect, it } from "vitest";
import {
  findActiveDietSession,
  findCurrentDietSession,
  findDietSessionBySlug,
  findDietSessionsBefore,
  findLatestClosedDietSession,
  findPreviousDietSession,
} from "./diet-session-repository";

describe("diet-session-repository 統合テスト", () => {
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

  describe("findActiveDietSession", () => {
    it("is_active=true の会期を返す", async () => {
      const session = await createSession({ is_active: true });

      const result = await findActiveDietSession();

      expect(result).not.toBeNull();
      expect(result?.is_active).toBe(true);
    });
  });

  describe("findCurrentDietSession", () => {
    it("指定日が範囲内の会期を返す", async () => {
      const session = await createSession({
        start_date: "2028-04-01",
        end_date: "2028-09-30",
        is_active: false,
      });

      const result = await findCurrentDietSession("2028-06-15");

      expect(result).not.toBeNull();
      expect(result?.id).toBe(session.id);
    });

    it("開始日ちょうどの日付で会期を返す", async () => {
      const session = await createSession({
        start_date: "2028-04-01",
        end_date: "2028-09-30",
        is_active: false,
      });

      const result = await findCurrentDietSession("2028-04-01");

      expect(result).not.toBeNull();
      expect(result?.id).toBe(session.id);
    });

    it("終了日ちょうどの日付で会期を返す", async () => {
      const session = await createSession({
        start_date: "2028-04-01",
        end_date: "2028-09-30",
        is_active: false,
      });

      const result = await findCurrentDietSession("2028-09-30");

      expect(result).not.toBeNull();
      expect(result?.id).toBe(session.id);
    });

    it("範囲外の日付では該当会期を返さない", async () => {
      const session = await createSession({
        start_date: "2032-04-01",
        end_date: "2032-09-30",
        is_active: false,
      });

      const result = await findCurrentDietSession("2032-10-01");

      if (result) {
        expect(result.id).not.toBe(session.id);
      } else {
        expect(result).toBeNull();
      }
    });
  });

  describe("findDietSessionBySlug", () => {
    it("slug で会期を取得できる", async () => {
      const slug = `test-repo-slug-${Date.now()}`;
      const session = await createSession({ slug });

      const result = await findDietSessionBySlug(slug);

      expect(result).not.toBeNull();
      expect(result?.id).toBe(session.id);
      expect(result?.slug).toBe(slug);
    });

    it("存在しない slug では null を返す", async () => {
      const result = await findDietSessionBySlug("non-existent-slug-999999999");

      expect(result).toBeNull();
    });
  });

  describe("findLatestClosedDietSession", () => {
    // findPreviousDietSession はアクティブ会期を起点にするため、閉会中は
    // ひとつ古い会期を返してしまう。こちらは end_date で直近の閉会を引く。
    it("指定日より前に閉会した直近の会期を返す", async () => {
      const older = await createSession({
        start_date: "2027-01-01",
        end_date: "2027-03-31",
        is_active: false,
      });
      const latest = await createSession({
        start_date: "2027-04-01",
        end_date: "2027-06-30",
        is_active: false,
      });

      const result = await findLatestClosedDietSession("2027-08-01");

      expect(result?.id).toBe(latest.id);
    });

    it("まだ閉会していない会期は返さない", async () => {
      const ongoing = await createSession({
        start_date: "2027-09-01",
        end_date: "2027-12-31",
        is_active: true,
      });

      const result = await findLatestClosedDietSession("2027-10-01");

      expect(result?.id).not.toBe(ongoing.id);
    });
  });

  describe("findPreviousDietSession", () => {
    it("指定日より前の直近の会期を返す", async () => {
      const session = await createSession({
        start_date: "2027-01-01",
        end_date: "2027-06-30",
        is_active: false,
      });

      const result = await findPreviousDietSession("2028-01-01");

      expect(result).not.toBeNull();
      // biome-ignore lint/style/noNonNullAssertion: toBeNull 後に安全
      expect(new Date(result!.start_date) < new Date("2028-01-01")).toBe(true);
    });

    it("指定日より前の会期がない場合は null を返す", async () => {
      const result = await findPreviousDietSession("1900-01-01");

      expect(result).toBeNull();
    });
  });

  describe("findDietSessionsBefore", () => {
    it("終了日基準では閉会済みの実会期だけを取得する", async () => {
      const closed = await createSession({
        start_date: "2041-04-01",
        end_date: "2041-05-30",
      });

      const ongoing = await createSession({
        start_date: "2041-05-01",
        end_date: "2041-06-02",
      });

      const boundary = await createSession({
        start_date: "2041-05-01",
        end_date: "2041-06-01",
      });

      const future = await createSession({
        start_date: "2041-07-01",
        end_date: "2041-07-31",
      });

      const sample = await createSession({
        start_date: "2041-04-01",
        end_date: "2041-05-31",
        is_sample: true,
      });

      const noSlug = await createSession({
        start_date: "2041-01-01",
        end_date: "2041-03-31",
        slug: null,
      });

      const result = await findDietSessionsBefore("2041-06-01", "end_date");

      const ids = result.map((session) => session.id);

      expect(ids).toContain(closed.id);
      expect(ids).not.toContain(ongoing.id);
      expect(ids).not.toContain(boundary.id);
      expect(ids).not.toContain(future.id);
      expect(ids).not.toContain(sample.id);
      expect(ids).not.toContain(noSlug.id);

      const latest = await findLatestClosedDietSession("2041-06-01");
      expect(latest?.id).toBe(closed.id);
    });

    it("指定日より前の slug 付き会期を新しい順に返す", async () => {
      const older = await createSession({
        start_date: "2026-01-01",
        end_date: "2026-03-31",
        is_active: false,
        slug: `test-past-older-${Date.now()}`,
      });
      const newer = await createSession({
        start_date: "2026-04-01",
        end_date: "2026-06-30",
        is_active: false,
        slug: `test-past-newer-${Date.now()}`,
      });
      const after = await createSession({
        start_date: "2026-08-01",
        end_date: "2026-09-30",
        is_active: false,
        slug: `test-past-after-${Date.now()}`,
      });
      const noSlug = await createSession({
        start_date: "2026-05-01",
        end_date: "2026-05-31",
        is_active: false,
        slug: null,
      });

      const result = await findDietSessionsBefore("2026-07-01");
      const ids = result.map((s) => s.id);

      expect(ids).toContain(older.id);
      expect(ids).toContain(newer.id);
      expect(ids).not.toContain(after.id);
      expect(ids).not.toContain(noSlug.id);
      expect(ids.indexOf(newer.id)).toBeLessThan(ids.indexOf(older.id));
    });
  });
});
