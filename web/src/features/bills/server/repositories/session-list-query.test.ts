import { afterEach, expect, it, vi } from "vitest";
import {
  countPublishedBillsByDietSession,
  findPublishedBillsByDietSession,
} from "./bill-repository";

vi.mock("server-only", () => ({}));
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it.each([
  "normal",
  "hard",
] as const)("一覧と件数の公開条件が一致する (%s)", async (level) => {
  vi.stubEnv("SUPABASE_URL", "http://127.0.0.1:1");
  vi.stubEnv("SUPABASE_SECRET_KEY", "fixture");
  vi.stubEnv("NODE_ENV", "production");
  vi.stubEnv("SHOW_SAMPLE_DATA", "true");
  const requests: URL[] = [];
  vi.stubGlobal("fetch", async (input: URL | string, init: RequestInit) => {
    const url = new URL(input);
    requests.push(url);
    if (init.method === "HEAD")
      return new Response(null, { headers: { "Content-Range": "0-0/1" } });
    return Response.json([
      { id: "published", bill_contents: [{ title: "表示" }] },
    ]);
  });
  const bills = await findPublishedBillsByDietSession("session-a", level);
  expect(await countPublishedBillsByDietSession("session-a", level)).toBe(
    bills.length
  );
  expect(requests).toHaveLength(2);
  for (const { searchParams } of requests) {
    expect(searchParams.get("diet_session_id")).toBe("eq.session-a");
    expect(searchParams.get("publish_status")).toBe("eq.published");
    expect(searchParams.get("is_sample")).toBe("in.(false)");
    expect(searchParams.get("bill_contents.difficulty_level")).toBe(
      `eq.${level}`
    );
    expect(searchParams.get("select")).toContain("bill_contents!inner(");
  }
  expect(requests[0].searchParams.get("select")).toBe(
    "id,name,status,proposal_type,submitted_date,thumbnail_url,article_kind,is_review_completed,bill_contents!inner(title)"
  );
});
