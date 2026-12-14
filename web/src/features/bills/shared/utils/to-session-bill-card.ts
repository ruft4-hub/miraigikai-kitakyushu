import type { BillContent, SessionBillCard } from "../types";

type Row = Omit<SessionBillCard, "bill_content"> & {
  bill_contents: Pick<BillContent, "title">[];
};

export function toSessionBillCard(row: Row): SessionBillCard {
  return {
    id: row.id,
    name: row.name,
    status: row.status,
    proposal_type: row.proposal_type,
    submitted_date: row.submitted_date,
    thumbnail_url: row.thumbnail_url,
    article_kind: row.article_kind,
    is_review_completed: row.is_review_completed,
    bill_content: row.bill_contents[0]
      ? { title: row.bill_contents[0].title }
      : undefined,
  };
}
