// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { createMockBill } from "@/app/dev/_lib/mock-data";
import { BillOfficialInfo } from "./bill-official-info";

describe("BillOfficialInfo", () => {
  const sourceUrl = "https://" + "example.com/bill";
  const resultUrl = "https://" + "example.com/result";

  it("議案番号と提出者を表示する", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({
          is_sample: false,
          bill_number: "第10号議案",
          proposer: "北九州市長",
        })}
      />
    );

    expect(screen.getByText("第10号議案")).toBeInTheDocument();
    expect(screen.getByText("北九州市長")).toBeInTheDocument();
  });

  it("公式資料へのリンクを表示する", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({
          is_sample: false,
          source_url: sourceUrl,
        })}
      />
    );

    const link = screen.getByRole("link", {
      name: "議案の公式資料（外部サイト）",
    });

    expect(link).toHaveAttribute("href", sourceUrl);
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  const sessionUrl = "https://www.city.kitakyushu.lg.jp/sigikai/g0100430.html";

  it("承認済み会期ページを会期情報として表示する", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({ is_sample: false, source_url: sessionUrl })}
      />
    );
    expect(
      screen.getByRole("link", { name: "会期情報（北九州市議会）" })
    ).toHaveAttribute("href", sessionUrl);
  });

  it.each([
    [
      "予算資料のテスト用URL",
      "https://www.city.kitakyushu.lg.jp/files/999999999.pdf#page=2",
    ],
    ["9月の既存資料", "https://www.city.kitakyushu.lg.jp/files/001227673.pdf"],
    ["別ホスト", "https://example.com/sigikai/g0100430.html"],
    ["クエリ付きURL", sessionUrl + "?q=other"],
    ["別の会期", "https://www.city.kitakyushu.lg.jp/sigikai/g0100431.html"],
  ])("%sは従来の公式資料ラベルを維持する", (_, url) => {
    render(
      <BillOfficialInfo
        bill={createMockBill({ is_sample: false, source_url: url })}
      />
    );
    expect(
      screen.getByRole("link", { name: "議案の公式資料（外部サイト）" })
    ).toHaveAttribute("href", url);
    expect(
      screen.queryByRole("link", { name: "会期情報（北九州市議会）" })
    ).not.toBeInTheDocument();
  });

  it("議決済みの場合は議決資料を表示する", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({
          is_sample: false,
          status: "decided",
          result_source_url: resultUrl,
        })}
      />
    );

    expect(
      screen.getByRole("link", {
        name: "議決結果の公式資料（外部サイト）",
      })
    ).toHaveAttribute("href", resultUrl);
  });

  it("審議中の場合は議決資料を表示しない", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({
          is_sample: false,
          status: "deliberating",
          result_source_url: resultUrl,
        })}
      />
    );

    expect(
      screen.queryByRole("link", {
        name: "議決結果の公式資料（外部サイト）",
      })
    ).not.toBeInTheDocument();
  });

  it("サンプル議案には公式情報欄を表示しない", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({
          is_sample: true,
          source_url: sourceUrl,
        })}
      />
    );

    expect(screen.queryByText("議案基本情報")).not.toBeInTheDocument();
  });

  it("不正なURLをリンクとして表示しない", () => {
    render(
      <BillOfficialInfo
        bill={createMockBill({
          is_sample: false,
          status: "decided",
          source_url: "javascript:alert(1)",
          result_source_url: "data:text/html,test",
        })}
      />
    );

    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });
});
