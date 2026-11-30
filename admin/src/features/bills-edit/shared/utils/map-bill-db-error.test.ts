import { describe, expect, it } from "vitest";
import { mapBillDbError } from "./map-bill-db-error";

describe("mapBillDbError", () => {
  it("AI自動生成版とレビュー完了の制約違反は日本語の説明を返す", () => {
    const error = {
      code: "23514",
      message:
        'new row for relation "bills" violates check constraint "chk_ai_generated_not_review_completed"',
    };

    expect(mapBillDbError(error, "update")).toBe(
      "AI自動生成版の記事はレビュー完了にできません。レビュー完了にする場合は、記事の種別を通常版に変更してください"
    );
  });

  it("別の CHECK 制約違反は元のメッセージを返す", () => {
    const error = {
      code: "23514",
      message: 'violates check constraint "other_constraint"',
    };

    expect(mapBillDbError(error, "create")).toBe(
      'Failed to create bill: violates check constraint "other_constraint"'
    );
  });

  it("その他のエラーは操作名つきの元のメッセージを返す", () => {
    const error = { code: "23505", message: "duplicate key value" };

    expect(mapBillDbError(error, "update")).toBe(
      "Failed to update bill: duplicate key value"
    );
  });
});

describe("地方議会向けの公開制約エラー", () => {
  it.each([
    [
      "23514",
      "chk_local_bill_publication_metadata",
      "公開するには、議案番号・提出者名・公式情報源URL・会期を設定してください。",
    ],
    [
      "23514",
      "chk_local_bill_council_structure",
      "提出院を未設定にし、地方議会向けの審議ステータス・提出区分を選択してください。",
    ],
    [
      "23514",
      "chk_local_bill_decision_metadata",
      "議決済みの議案には、議決日・議決結果・議決情報源URLを設定してください。",
    ],
    [
      "23503",
      "fk_local_bill_publication_session",
      "実際の議案を公開するには、実データの会期を選択してください。",
    ],
  ])("制約違反を日本語に変換する: %s %s", (code, constraint, expected) => {
    const error = {
      code,
      message: `violates constraint "${constraint}"`,
    };

    expect(mapBillDbError(error, "create")).toBe(expected);
    expect(mapBillDbError(error, "update")).toBe(expected);
  });
});
