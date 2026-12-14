import { expect, it } from "vitest";
import { toSessionBillCard } from "./to-session-bill-card";

it("カードの公開項目だけを返し、結合先の余分な項目も除外する", () => {
  const row = {
    id: "public-id",
    name: "公開議案",
    status: "decided",
    proposal_type: "mayor",
    submitted_date: null,
    thumbnail_url: null,
    article_kind: "standard",
    is_review_completed: true,
    knowledge_source: "PRIVATE_FIELD_MARKER",
    bill_contents: [
      { title: "掲載タイトル", content: "UNUSED_CONTENT_MARKER" },
    ],
  } as const;
  const card = toSessionBillCard({
    ...row,
    bill_contents: [...row.bill_contents],
  });
  expect(card).toStrictEqual({
    id: "public-id",
    name: "公開議案",
    status: "decided",
    proposal_type: "mayor",
    submitted_date: null,
    thumbnail_url: null,
    article_kind: "standard",
    is_review_completed: true,
    bill_content: { title: "掲載タイトル" },
  });
});
