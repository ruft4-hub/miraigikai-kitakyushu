// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  createMockBill,
  createMockBillContent,
} from "@/app/dev/_lib/mock-data";
import { BillDetailClient } from "../../client/components/bill-detail/bill-detail-client";
import { getBillDetailClientProps } from "./get-bill-detail-client-props";

// The disabled chat widget imports styles that jsdom's module loader cannot load.
vi.mock("@/features/chat/client/components/chat-button", () => ({
  ChatButton: () => {
    throw new Error("有料AI無効時にチャットが表示されました");
  },
}));

describe("議案詳細のクライアント向けprops", () => {
  it.each([
    ["normal", "normal", false],
    ["hard", "hard", false],
    ["hard", "normal", true],
  ] as const)("要求が%s、取得が%sの場合に必要な値だけを渡す", (requested, actual, fallback) => {
    const bill = {
      ...createMockBill({
        knowledge_source: "架空の内部ナレッジ",
        bill_content: createMockBillContent({ difficulty_level: actual }),
      }),
      internal_review_note: "架空の内部メモ",
    };

    const props = getBillDetailClientProps(bill, requested);
    expect(props).toStrictEqual({
      currentDifficulty: requested,
      isDifficultyFallback: fallback,
    });

    render(
      <BillDetailClient {...props} hasInterviewConfig={false}>
        <article>{bill.bill_content?.content}</article>
      </BillDetailClient>
    );

    expect(screen.getByRole("article").textContent).toBe(
      bill.bill_content?.content
    );
    if (fallback) {
      expect(screen.getByRole("status")).toHaveTextContent(
        "詳細版は現在準備中です。通常版の情報を表示しています。"
      );
    } else {
      expect(screen.queryByRole("status")).not.toBeInTheDocument();
    }
  });
});
