// 会議結果の掲載順。jsonb はキー順を保持しないため、並べ替えにだけ使う。
// 表示する会派は議案ごとの賛否データで決まり、ここにない会派も末尾に表示する。
const COUNCIL_GROUP_ORDER = [
  "自民党・無所属の会",
  "公明党",
  "市民とともに北九州",
  "日本共産党",
  "北九州党",
  "北九州会",
  "緑の風",
  "まるまる戸八会",
  "日本維新の会",
  "変革と成長",
];

function getCouncilGroupRank(group: string) {
  const index = COUNCIL_GROUP_ORDER.indexOf(group);
  return index === -1 ? COUNCIL_GROUP_ORDER.length : index;
}

const VOTE_LABELS = {
  "○": "賛成",
  "×": "反対",
  "△": "賛否双方あり",
  "―": "欠席等により賛否表明なし",
} as const;

type VoteSymbol = keyof typeof VOTE_LABELS;

const VOTE_COLORS: Record<VoteSymbol, string> = {
  "○": "text-green-700",
  "×": "text-red-700",
  "△": "text-amber-700",
  "―": "text-gray-600",
};

function isVoteSymbol(value: unknown): value is VoteSymbol {
  return typeof value === "string" && Object.hasOwn(VOTE_LABELS, value);
}

interface LocalCouncilVotesProps {
  voteSymbols: unknown;
  resultSourceUrl: string | null;
}

function getOfficialSourceUrl(value: string | null) {
  if (!value) return null;

  try {
    const url = new URL(value);

    if (
      url.protocol === "https:" &&
      url.hostname === "www.city.kitakyushu.lg.jp" &&
      !url.username &&
      !url.password &&
      !url.port
    ) {
      return url.href;
    }
  } catch {
    return null;
  }

  return null;
}

export function LocalCouncilVotes({
  voteSymbols,
  resultSourceUrl,
}: LocalCouncilVotesProps) {
  if (
    !voteSymbols ||
    typeof voteSymbols !== "object" ||
    Array.isArray(voteSymbols)
  ) {
    return null;
  }

  const votes = Object.entries(voteSymbols).sort(
    ([a], [b]) => getCouncilGroupRank(a) - getCouncilGroupRank(b)
  );

  if (votes.length === 0) return null;

  const sourceUrl = getOfficialSourceUrl(resultSourceUrl);

  return (
    <section
      aria-labelledby="local-council-votes-heading"
      className="my-6 rounded-lg border border-gray-200 bg-white p-4"
    >
      <h2 id="local-council-votes-heading" className="mb-4 text-lg font-bold">
        会派別の賛否状況
      </h2>

      <div className="divide-y divide-gray-200">
        {votes.map(([group, symbol]) => (
          <div
            key={group}
            className="flex flex-wrap items-center justify-between gap-2 py-3"
          >
            <span className="text-sm font-medium">{group}</span>

            {isVoteSymbol(symbol) ? (
              <span className={`text-sm font-semibold ${VOTE_COLORS[symbol]}`}>
                {symbol} {VOTE_LABELS[symbol]}
              </span>
            ) : (
              <span className="text-sm text-gray-600">データ未確認</span>
            )}
          </div>
        ))}
      </div>

      <p className="mt-4 text-xs text-gray-600">
        会派単位の賛否であり、議員個人の投票結果ではありません。
      </p>

      {sourceUrl && (
        <a
          href={sourceUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-block text-sm text-blue-700 underline"
        >
          出典：北九州市議会 公式議決結果資料
        </a>
      )}
    </section>
  );
}
