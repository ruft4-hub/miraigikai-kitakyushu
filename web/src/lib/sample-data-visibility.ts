import "server-only";

/**
 * 開発環境で明示的に許可した場合のみ、
 * 一般閲覧画面でサンプルデータを取得する。
 */
export function getVisibleSampleFlags(): boolean[] {
  const showSamples =
    process.env.NODE_ENV === "development" &&
    process.env.SHOW_SAMPLE_DATA === "true";

  return showSamples ? [false, true] : [false];
}
