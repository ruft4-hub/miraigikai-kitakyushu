import { describe, expect, it } from "vitest";
import { billCreateSchema, billUpdateSchema } from "./index";

const schema = billCreateSchema.pick({
  bill_number: true,
  proposer: true,
  source_url: true,
  result_source_url: true,
  is_sample: true,
});

describe("地方議会向け議案情報", () => {
  it("正常な議案情報を受け付ける", () => {
    const input = {
      bill_number: "議案第1号",
      proposer: "市長",
      source_url: "https://example.com/bill",
      result_source_url: "https://example.com/result",
      is_sample: false,
    };
    expect(schema.parse(input)).toEqual(input);
  });

  it("前後の空白を取り除く", () => {
    expect(
      schema.parse({
        bill_number: "  議案第1号  ",
        proposer: "  市長  ",
      })
    ).toEqual({
      bill_number: "議案第1号",
      proposer: "市長",
    });
  });

  it("空欄をnullに変換する", () => {
    expect(
      schema.parse({
        bill_number: "",
        proposer: " ",
        source_url: "",
        result_source_url: "",
      })
    ).toEqual({
      bill_number: null,
      proposer: null,
      source_url: null,
      result_source_url: null,
    });
  });

  it("既存データとの互換性を維持する", () => {
    expect(schema.parse({})).toEqual({});
  });

  it("部分更新でサンプル判定を上書きしない", () => {
    expect(billUpdateSchema.partial().parse({})).toEqual({});
  });

  it("議案番号の文字数超過を拒否する", () => {
    expect(
      schema.safeParse({
        bill_number: "あ".repeat(101),
      }).success
    ).toBe(false);
  });

  it("提出者名の文字数超過を拒否する", () => {
    expect(
      schema.safeParse({
        proposer: "あ".repeat(201),
      }).success
    ).toBe(false);
  });

  it.each([
    "http://example.com",
    "https://example.com",
    "HTTPS://example.com",
  ])("正常なURLを許可する: %s", (url) => {
    expect(
      schema.safeParse({
        source_url: url,
        result_source_url: url,
      }).success
    ).toBe(true);
  });

  it.each([
    "javascript:alert(1)",
    "ftp://example.com",
    "https://",
    "https:example.com",
    "https://user:password@example.com",
    "not-a-url",
  ])("不正なURLを拒否する: %s", (url) => {
    expect(schema.safeParse({ source_url: url }).success).toBe(false);
    expect(schema.safeParse({ result_source_url: url }).success).toBe(false);
  });

  it("文字列のサンプル判定を拒否する", () => {
    expect(
      schema.safeParse({
        is_sample: "false",
      }).success
    ).toBe(false);
  });
});
