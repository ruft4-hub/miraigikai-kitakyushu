import { Info } from "lucide-react";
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

  const number = bill.bill_number?.trim();
  const isReconsidered =
    bill.id === "51cde74b-5e30-5695-b1fa-9d954c6082ba" &&
    number === "議案第157号";
  const name = bill.name?.trim();
  const showNumber = number && !name?.startsWith(number);
  const sourceUrl = getSafeOfficialUrl(bill.source_url);
  const resultSourceUrl =
    bill.status === "decided"
      ? getSafeOfficialUrl(bill.result_source_url)
      : null;

  return (
    <section className="my-6 rounded-lg border bg-white p-4">
      <h2 className="mb-4 font-bold">議案基本情報</h2>

      <dl className="flex flex-col gap-3 text-sm">
        <div className="grid gap-1 sm:grid-cols-[7rem_minmax(0,1fr)] sm:gap-4">
          <dt className="text-mirai-text-secondary">公式議案件名</dt>
          <dd className="min-w-0 leading-relaxed [overflow-wrap:anywhere]">
            {showNumber && <span>{number}</span>}
            {showNumber && name && "　"}
            {name || (!number && "情報未登録")}
            {isReconsidered && (
              <div className="mt-2 space-y-1 text-mirai-text-secondary">
                <p>
                  <a
                    className="text-primary-accent underline"
                    href="https://www.city.kitakyushu.lg.jp/files/001240172.pdf#page=213"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    定例会議案書（210頁）
                  </a>
                  では第156号と共通の件名です。第157号の対象は北九州市小倉城、小倉城庭園、北九州市立勝山公園、北九州市立あさの汐風公園です。
                </p>
                <p>
                  <a
                    className="text-primary-accent underline"
                    href="https://www.city.kitakyushu.lg.jp/files/001243567.pdf"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    再議書の件名
                  </a>
                  ：{number}　指定管理者の指定について（北九州市小倉城等）
                </p>
              </div>
            )}
          </dd>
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
          {isReconsidered && resultSourceUrl && (
            <a
              className="text-primary-accent underline"
              href="https://www.city.kitakyushu.lg.jp/files/001244448.pdf#page=1"
              target="_blank"
              rel="noopener noreferrer"
            >
              12月23日 再議の議決結果（北九州市議会・PDF）
            </a>
          )}
        </div>
      </div>
      <div className="mt-4 flex items-start gap-2 rounded-lg bg-gray-50 p-3 text-sm leading-relaxed text-mirai-text-secondary">
        <Info aria-hidden="true" className="mt-1 size-4 shrink-0" />
        <div>
          <p>
            本記事は北九州市議会の公式資料をもとに作成しています。今後の議会の動向や公式資料の確認状況に応じて、解説内容や議決結果などを更新・修正する場合がございます。
          </p>
        </div>
      </div>
    </section>
  );
}
