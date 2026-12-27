import { expect, it, vi } from "vitest";
import { getCouncilCards } from "./get-council-cards";

const { from } = vi.hoisted(() => ({ from: vi.fn() }));
vi.mock("server-only", () => ({}));
vi.mock("next/cache", () => ({ unstable_cache: (fn: unknown) => fn }));
vi.mock("@mirai-gikai/supabase", () => ({
  createAdminClient: () => ({ from }),
}));

it("公開・会期・難易度・非サンプルに限定し、内部列と議決前の結果を渡さない", async () => {
  const query = {
    select: vi.fn().mockReturnThis(),
    eq: vi.fn().mockReturnThis(),
    in: vi.fn().mockReturnThis(),
    order: vi.fn().mockReturnThis(),
    data: [
      {
        id: "public",
        status: "submitted",
        name: "公開例",
        knowledge_source: "INTERNAL",
        decision_result: "INTERNAL",
        decision_date: "INTERNAL",
        bill_contents: [
          { title: "公開例", summary: "要約", content: "INTERNAL" },
        ],
        bills_tags: [
          { tags: { id: "tag", featured_priority: 1 } },
          { tags: { id: "INTERNAL", featured_priority: null } },
        ],
      },
    ],
    error: null,
  };
  from.mockReturnValue(query);
  const result = await getCouncilCards("dec", "hard");
  expect(from).toHaveBeenCalledWith("bills");
  expect(query.select).toHaveBeenCalledWith(
    "id,bill_number,name,is_featured,status,decision_result,decision_date,submitted_date,bill_contents!inner(title,summary),bills_tags(tags(id,featured_priority))"
  );
  expect(query.eq).toHaveBeenCalledWith("publish_status", "published");
  expect(query.eq).toHaveBeenCalledWith("diet_session_id", "dec");
  expect(query.eq).toHaveBeenCalledWith(
    "bill_contents.difficulty_level",
    "hard"
  );
  expect(query.in).toHaveBeenCalledWith("is_sample", [false]);
  expect(result).toMatchObject([
    {
      id: "public",
      title: "公開例",
      summary: "要約",
      tagIds: ["tag"],
      result: null,
      decisionDate: null,
    },
  ]);
  expect(JSON.stringify(result)).not.toContain("INTERNAL");
});

it("集計期間より前は公開中の非サンプルの注目だけを会期横断で取得する", async () => {
  const query = {
    select: vi.fn().mockReturnThis(),
    eq: vi.fn().mockReturnThis(),
    in: vi.fn().mockReturnThis(),
    order: vi.fn().mockReturnThis(),
    data: [
      {
        id: "old",
        is_featured: true,
        status: "decided",
        bill_contents: [{ title: "過去の注目" }],
        bills_tags: [],
      },
    ],
    error: null,
  };
  from.mockReturnValue(query);
  expect(await getCouncilCards(["past", "older"], "normal")).toMatchObject([
    { id: "old", featured: true },
  ]);
  expect(query.in).toHaveBeenCalledWith("diet_session_id", ["past", "older"]);
  expect(query.in).toHaveBeenCalledWith("is_sample", [false]);
  expect(query.eq).toHaveBeenCalledWith("is_featured", true);
  expect(query.eq).toHaveBeenCalledWith("publish_status", "published");
  expect(query.eq).toHaveBeenCalledWith(
    "bill_contents.difficulty_level",
    "normal"
  );
});
