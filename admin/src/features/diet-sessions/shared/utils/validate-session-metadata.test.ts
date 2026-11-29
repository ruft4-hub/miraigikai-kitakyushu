import { describe, expect, it } from "vitest";
import { validateSessionMetadata } from "./validate-session-metadata";

describe("validateSessionMetadata", () => {
  const sample = {
    session_type: null,
    source_url: null,
    is_sample: true,
  };

  const real = {
    session_type: "regular",
    source_url: "https://example.com/session",
    is_sample: false,
  };

  it("サンプルデータの未設定を許容する", () => {
    expect(validateSessionMetadata(sample)).toBeNull();
  });

  it("定例会を許容する", () => {
    expect(validateSessionMetadata(real)).toBeNull();
  });

  it("臨時会を許容する", () => {
    expect(
      validateSessionMetadata({
        ...real,
        session_type: "extraordinary",
      })
    ).toBeNull();
  });

  it("HTTP形式のURLを許容する", () => {
    expect(
      validateSessionMetadata({
        ...real,
        source_url: "http://example.com/session",
      })
    ).toBeNull();
  });

  it("URLの前後の空白を許容する", () => {
    expect(
      validateSessionMetadata({
        ...real,
        source_url: "  https://example.com/session  ",
      })
    ).toBeNull();
  });

  it("不正な会期区分を拒否する", () => {
    expect(
      validateSessionMetadata({
        ...sample,
        session_type: "unknown",
      })
    ).toBe("会期区分が不正です");
  });

  it("不正なサンプル判定を拒否する", () => {
    expect(
      validateSessionMetadata({
        ...sample,
        is_sample: "true",
      })
    ).toBe("サンプル判定が不正です");
  });

  it.each([
    "invalid-url",
    "ftp://example.com",
    "javascript:alert(1)",
    "https://user:password@example.com",
    "https:example.com",
    123,
  ])("不正なURLを拒否する: %s", (source_url) => {
    expect(
      validateSessionMetadata({
        ...sample,
        source_url,
      })
    ).not.toBeNull();
  });

  it("実データには会期区分が必要", () => {
    expect(
      validateSessionMetadata({
        ...real,
        session_type: null,
      })
    ).toBe("実データには会期区分が必要です");
  });

  it.each([
    null,
    "",
    "   ",
  ])("実データには公式情報源URLが必要: %s", (source_url) => {
    expect(
      validateSessionMetadata({
        ...real,
        source_url,
      })
    ).toBe("実データには公式情報源URLが必要です");
  });
});
