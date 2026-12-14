// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { ComingSoonSection } from "./coming-soon-section";

it("空の予告を出さず公式リンクを保ち、掲載予定があれば表示する", () => {
  const { rerender } = render(<ComingSoonSection bills={[]} />);
  expect(screen.queryByText("Coming soon")).toBeNull();
  expect(screen.queryByRole("heading")).toBeNull();
  expect(screen.getByRole("link").getAttribute("href")).toContain(
    "city.kitakyushu.lg.jp"
  );
  rerender(
    <ComingSoonSection
      bills={[
        {
          id: "planned",
          name: "掲載予定の議案",
          title: null,
          originating_house: null,
          shugiin_url: null,
        },
      ]}
    />
  );
  expect(screen.getByText("掲載予定の議案")).toBeTruthy();
});
