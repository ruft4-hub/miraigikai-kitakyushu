import { expect, it, vi } from "vitest";
import { findLinkableDietSessions } from "@/features/diet-sessions/server/repositories/diet-session-repository";
import { getCachedPublishedBillCount } from "./get-published-bill-count";
import { getSessionDirectory } from "./get-session-directory";

vi.mock("server-only", () => ({}));
vi.mock("next/cache", () => ({ unstable_cache: (fn: unknown) => fn }));
vi.mock(
  "@/features/bill-difficulty/server/loaders/get-difficulty-level",
  () => ({ getDifficultyLevel: () => "normal" })
);
vi.mock(
  "@/features/diet-sessions/server/repositories/diet-session-repository",
  () => ({ findLinkableDietSessions: vi.fn() })
);
vi.mock("./get-published-bill-count", () => ({
  getCachedPublishedBillCount: vi.fn(),
}));

it("一時失敗と正常な0件を区別し、次回の成功を反映する", async () => {
  const session = {
    id: "1",
    slug: "session-1",
    name: "定例会",
    start_date: "2026-12-01",
    end_date: "2026-12-20",
    session_type: null,
    is_sample: false,
  };
  vi.mocked(findLinkableDietSessions).mockResolvedValue([session]);
  vi.mocked(getCachedPublishedBillCount)
    .mockRejectedValueOnce(new Error("fixture"))
    .mockResolvedValueOnce(0)
    .mockResolvedValueOnce(2);
  const log = vi.spyOn(console, "error").mockImplementation(() => {});
  try {
    expect(await getSessionDirectory()).toBeNull();
    expect(await getSessionDirectory()).toEqual([]);
    expect(await getSessionDirectory()).toEqual([{ session, billCount: 2 }]);
  } finally {
    log.mockRestore();
  }
});
