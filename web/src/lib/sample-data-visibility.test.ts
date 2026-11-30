import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

import { getVisibleSampleFlags } from "./sample-data-visibility";

describe("getVisibleSampleFlags", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it.each([
    ["development", "true", [false, true]],
    ["development", "false", [false]],
    ["development", undefined, [false]],
    ["production", "true", [false]],
    ["production", "false", [false]],
    ["test", "true", [false]],
  ] as const)("NODE_ENV=%s, SHOW_SAMPLE_DATA=%s", (nodeEnv, showSamples, expected) => {
    vi.stubEnv("NODE_ENV", nodeEnv);
    vi.stubEnv("SHOW_SAMPLE_DATA", showSamples);

    expect(getVisibleSampleFlags()).toEqual(expected);
  });
});
