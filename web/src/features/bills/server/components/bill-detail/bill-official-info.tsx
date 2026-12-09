import type { BillWithContent } from "../../../shared/types";

const APPROVED_SESSION_URL =
  "https://www.city.kitakyushu.lg.jp/sigikai/g0100430.html";

function getSafeOfficialUrl(value: string | null): string | null {
  if (!value) return null;

  try {
    const url = new URL(value);

    if (
      !["http:", "https:"].includes(url.protocol) ||
      !url.hostname ||
      url.username ||
      url.password
    ) {
      return null;
    }

    return url.href;
  } catch {
    return null;
  }
}

export function BillOfficialInfo({ bill }: { bill: BillWithContent }) {
  if (bill.is_sample) return null;

  const sourceUrl = getSafeOfficialUrl(bill.source_url);
  const resultSourceUrl =
    bill.status === "decided"
      ? getSafeOfficialUrl(bill.result_source_url)
      : null;

  return (
    <section className="my-6 rounded-lg border bg-white p-4">
      <h2 className="mb-4 font-bold">議案基本情報</h2>

      <dl className="flex flex-col gap-3 text-sm">
        <div className="flex justify-between gap-4">
          <dt className="text-mirai-text-secondary">議案番号</dt>
          <dd>{bill.bill_number || "情報未登録"}</dd>
        </div>
        <div className="flex justify-between gap-4">
          <dt className="text-mirai-text-secondary">提出者</dt>
          <dd>{bill.proposer || "情報未登録"}</dd>
        </div>
      </dl>

      <div className="mt-4 border-t pt-4">
        <h3 className="mb-2 text-sm font-bold">公式情報源</h3>

        <div className="flex flex-col gap-2 text-sm">
          {sourceUrl ? (
            <a
              href={sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary-accent underline"
            >
              {bill.source_url === APPROVED_SESSION_URL
                ? "会期情報（北九州市議会）"
                : "議案の公式資料（外部サイト）"}
            </a>
          ) : (
            <p className="text-mirai-text-secondary">
              議案の情報源は未登録です
            </p>
          )}

          {resultSourceUrl && (
            <a
              href={resultSourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary-accent underline"
            >
              議決結果の公式資料（外部サイト）
            </a>
          )}
        </div>
      </div>
    </section>
  );
}
