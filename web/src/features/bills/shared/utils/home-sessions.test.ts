import { expect, it } from "vitest";
import { homeSessions } from "./home-sessions";

const entry = (
  name: string,
  regular = false,
  billCount = 1,
  is_sample = false
) => ({
  session: {
    name,
    session_type: regular ? "regular" : "extraordinary",
    is_sample,
  },
  billCount,
});
const old = entry("秋", true),
  regular = entry("冬", true),
  extra = entry("年末"),
  next = entry("年始"),
  spring = entry("春", true);
it.each([
  ["定例会のみ", [regular, old], [regular], [old]],
  ["臨時会1回", [extra, regular, old], [extra, regular], [old]],
  ["複数の臨時会", [next, extra, regular], [next, extra, regular], []],
  [
    "新定例会が公開済み",
    [spring, next, extra, regular],
    [spring],
    [next, extra, regular],
  ],
  ["年をまたぐ", [next, regular, old], [next, regular], [old]],
  [
    "空の定例会・サンプルを除外",
    [entry("非公開", true, 0), entry("例", true, 1, true), extra, regular],
    [extra, regular],
    [],
  ],
  ["臨時会のみ", [next, extra], [next, extra], []],
  ["公開なし", [], [], []],
] as const)("%s", (label, all, current, past) => {
  expect(homeSessions(all), label).toEqual({ current, past });
});
