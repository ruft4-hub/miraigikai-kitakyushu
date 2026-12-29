// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { SluggedDietSession } from "@/features/diet-sessions/shared/types";
import { PastSessionList } from "./past-session-list";

const session = (
  overrides: Partial<SluggedDietSession> = {}
): SluggedDietSession => ({
  id: "s220",
  session_type: null,
  source_url: null,
  is_sample: true,
  name: "第220回臨時国会",
  slug: "220-rinji",
  shugiin_url: null,
  start_date: "2025-10-24",
  end_date: "2025-12-17",
  is_active: false,
  created_at: "2025-10-01T00:00:00Z",
  updated_at: "2025-10-01T00:00:00Z",
  ...overrides,
});

describe("PastSessionList", () => {
  it("会期ごとに名前・期間・件数を出し、会期の議案一覧へリンクする", () => {
    render(
      <PastSessionList
        sessions={[
          { session: session(), billCount: 23 },
          {
            session: session({
              id: "s219",
              name: "第219回臨時国会",
              slug: "219-rinji",
              start_date: "2025-08-01",
              end_date: "2025-08-05",
            }),
            billCount: 4,
          },
        ]}
      />
    );

    expect(
      screen.getByRole("heading", { name: "会期から議案を探す" })
    ).toBeInTheDocument();
    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute("href", "/kokkai/220-rinji/bills");
    expect(links[0]).toHaveTextContent("第220回臨時国会");
    expect(links[0]).toHaveTextContent("2025/10/24 〜 から2025/12/17まで");
    expect(links[0]).toHaveTextContent("23件");
    expect(links[1]).toHaveAttribute("href", "/kokkai/219-rinji/bills");
  });

  it("区分が会期名に含まれるときもリンクと件数を保ち区分の別表示だけを省く", () => {
    const name = "令和8年9月定例会";
    render(
      <PastSessionList
        sessions={[
          {
            session: session({
              name,
              session_type: "regular",
              is_sample: false,
            }),
            billCount: 69,
          },
        ]}
      />
    );
    expect(
      screen.queryByText("定例会", { exact: true })
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /令和8年9月定例会.*掲載69件/ })
    ).toHaveAttribute("href", "/kokkai/220-rinji/bills");
  });

  it("定例会とサンプル表示を出す", () => {
    render(
      <PastSessionList
        sessions={[
          {
            session: session({ session_type: "regular" }),
            billCount: 0,
          },
        ]}
      />
    );
    expect(screen.getByText("定例会", { exact: true })).toBeInTheDocument();
    expect(screen.getByText("サンプルデータ")).toBeInTheDocument();
  });

  it("実データにはサンプル表示を出さない", () => {
    render(
      <PastSessionList
        sessions={[
          {
            session: session({
              session_type: "extraordinary",
              is_sample: false,
            }),
            billCount: 0,
          },
        ]}
      />
    );
    expect(screen.getByText("臨時会", { exact: true })).toBeInTheDocument();
    expect(screen.queryByText("サンプルデータ")).not.toBeInTheDocument();
  });

  it("正常な0件と取得失敗を区別する", () => {
    const { rerender } = render(<PastSessionList sessions={[]} />);

    expect(
      screen.getByText("現在、表示できる会期はありません。")
    ).toBeInTheDocument();
    rerender(<PastSessionList sessions={null} />);
    expect(screen.getByText(/読み込めませんでした/)).toBeInTheDocument();
  });
});
