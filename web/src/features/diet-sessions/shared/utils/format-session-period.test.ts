import { expect, it } from "vitest";
import { formatUiDate } from "@/lib/utils/date";
import { formatSessionPeriod } from "./format-session-period";

it("同年・年越し・うるう日も両端を省略しない", () => {
  expect(formatSessionPeriod("2025-10-24", "2025-12-17")).toEqual([
    "2025/10/24",
    "2025/12/17",
  ]);
  expect(formatSessionPeriod("2025-12-24", "2026-06-21")).toEqual([
    "2025/12/24",
    "2026/06/21",
  ]);
  expect(formatUiDate("2024-02-29")).toBe("2024/02/29");
  expect(formatSessionPeriod("2025-02-29", "2025-03-01")).toBeNull();
  expect(formatUiDate("2026-12-31T15:00:00Z")).toBe("2027/01/01");
});
