// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DietSession } from "../../shared/types";
import { DietSessionBillList } from "./diet-session-bill-list";

vi.mock("./bill-list-with-status-filter", () => ({
  BillListWithStatusFilter: () => null,
}));

afterEach(cleanup);

const session: DietSession = {
  id: "test-session",
  name: "会期情報テスト",
  slug: "test-session",
  shugiin_url: null,
  session_type: "regular",
  source_url: "https://example.com/session",
  is_sample: true,
  is_active: false,
  start_date: "2026-11-01",
  end_date: "2026-11-30",
  created_at: "2026-11-01T00:00:00Z",
  updated_at: "2026-11-01T00:00:00Z",
};

describe("DietSessionBillList", () => {
  it.each([
    ["regular", "令和8年9月定例会"],
    ["extraordinary", "令和8年12月臨時会"],
  ] as const)("会期名に区分が含まれるときは重複させない: %s", (session_type, name) => {
    render(
      <DietSessionBillList
        session={{ ...session, name, session_type }}
        bills={[]}
      />
    );
    expect(screen.queryByText(/会期区分：/)).not.toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "過去の議案" })
    ).toBeInTheDocument();
    expect(screen.getByText(name)).toBeInTheDocument();
    expect(screen.getByText("掲載0件")).toBeInTheDocument();
  });

  it("定例会とサンプル注意書きを表示する", () => {
    render(<DietSessionBillList session={session} bills={[]} />);
    expect(screen.getByText("会期区分：定例会")).toBeInTheDocument();
    expect(
      screen.getByText(/この会期はサンプルデータです/)
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "参考リンク（サンプル）" })
    ).toHaveAttribute("href", session.source_url);
  });

  it("実データには公式情報源リンクを表示する", () => {
    render(
      <DietSessionBillList
        session={{
          ...session,
          session_type: "extraordinary",
          is_sample: false,
        }}
        bills={[]}
      />
    );
    expect(screen.getByText("会期区分：臨時会")).toBeInTheDocument();
    expect(
      screen.queryByText(/この会期はサンプルデータです/)
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "公式会期情報へ" })
    ).toHaveAttribute("href", session.source_url);
  });

  it.each([
    "javascript:alert(1)",
    "ftp://example.com",
    "invalid-url",
    "https://user:password@example.com",
    null,
  ])("不正または未設定のURLを表示しない: %s", (source_url) => {
    render(
      <DietSessionBillList session={{ ...session, source_url }} bills={[]} />
    );
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("従来の会期データにも対応する", () => {
    render(
      <DietSessionBillList
        session={{
          ...session,
          session_type: null,
          source_url: null,
        }}
        bills={[]}
      />
    );
    expect(screen.queryByText(/会期区分：/)).not.toBeInTheDocument();
    expect(
      screen.getByText("この会期の掲載議案はまだありません")
    ).toBeInTheDocument();
  });
});
