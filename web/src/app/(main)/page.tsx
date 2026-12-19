import { ArrowRight } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { Container } from "@/components/layouts/container";
import { About } from "@/components/top/about";
import { ComingSoonSection } from "@/components/top/coming-soon-section";
import { getDifficultyLevel } from "@/features/bill-difficulty/server/loaders/get-difficulty-level";
import { BillDisclaimer } from "@/features/bills/client/components/bill-detail/bill-disclaimer";
import { BillSearchOverlay } from "@/features/bills/client/components/bill-search-overlay";
import { CouncilCards } from "@/features/bills/server/components/council-cards";
import { PastSessionList } from "@/features/bills/server/components/past-session-list";
import { getComingSoonBills } from "@/features/bills/server/loaders/get-coming-soon-bills";
import { getCouncilCards } from "@/features/bills/server/loaders/get-council-cards";
import { getFeaturedTags } from "@/features/bills/server/loaders/get-featured-tags";
import { getSessionDirectory } from "@/features/bills/server/loaders/get-session-directory";
import { getSuggestableBills } from "@/features/bills/server/loaders/get-suggestable-bills";
import {
  councilCategories,
  councilGroups,
  singleCategoryTags,
} from "@/features/bills/shared/utils/council-groups";
import { countTagChipItems } from "@/features/bills/shared/utils/tag-chip-items";
import { CurrentDietSession } from "@/features/diet-sessions/client/components/current-diet-session";
import { getCurrentDietSession } from "@/features/diet-sessions/server/loaders/get-current-diet-session";
import { routes } from "@/lib/routes";
import { getJapanTime } from "@/lib/utils/date";

export default async function Home() {
  const now = getJapanTime();
  const [directory, current, level, tags, rawSuggestions, planned] =
    await Promise.all([
      getSessionDirectory(),
      getCurrentDietSession(now).catch(() => {
        console.error("Failed to load council calendar");
        return undefined;
      }),
      getDifficultyLevel(),
      getFeaturedTags(),
      getSuggestableBills(),
      getComingSoonBills(),
    ]);
  const suggestions = rawSuggestions.map((b) => ({
    ...b,
    tags: singleCategoryTags(b.tags),
  }));
  const latest = directory?.[0];
  const cards = latest ? await getCouncilCards(latest.session.id, level) : null;
  const verified = latest && cards?.length === latest.billCount ? cards : null;
  const groups = councilGroups(tags, verified ?? []);
  return (
    <>
      <Container className="pt-24 pb-8 md:pt-6">
        <h1 className="mb-4 text-balance text-xl font-extrabold leading-snug text-stone-900 sm:text-2xl">
          <span className="inline-block">北九州市議会を、</span>
          <span className="inline-block">もっと身近に、</span>
          <span className="inline-block">もっとわかりやすく。</span>
        </h1>
        <section className="space-y-3 rounded-2xl bg-mirai-light-gradient p-4 sm:p-5">
          <CurrentDietSession session={current} now={now} />
          {latest ? (
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-amber-900/15 pt-3">
              <div>
                <p className="text-xs font-medium text-stone-600">
                  最新の掲載会期
                </p>
                <h2 className="font-bold">
                  {latest.session.name}
                  {latest.session.is_sample ? "（サンプル）" : ""}
                </h2>
              </div>
              <Link
                href={routes.kokkaiSessionBills(latest.session.slug) as Route}
                className="inline-flex min-h-11 items-center gap-2 rounded-full bg-primary-accent px-4 text-sm font-bold text-white hover:underline"
              >
                全{latest.billCount}議案を見る
                <ArrowRight aria-hidden className="size-4" />
              </Link>
            </div>
          ) : (
            <p>
              {directory
                ? "現在、表示できる会期はありません。"
                : "会期一覧を読み込めませんでした。時間をおいて再度ご確認ください。"}
            </p>
          )}
        </section>
        {verified && (
          <nav aria-label="カテゴリー別の議案" className="mt-5">
            <h2 className="mb-2 text-base font-bold">カテゴリーから探す</h2>
            <div className="flex flex-wrap gap-2">
              {verified.some((b) => b.featured) && (
                <a
                  href="#featured"
                  className="flex min-h-10 items-center rounded-full bg-amber-300 px-3 text-sm font-bold text-stone-900"
                >
                  注目
                </a>
              )}
              <div className="council-grid w-full">
                {groups.map(({ tag, bills }) => (
                  <a
                    key={tag.id}
                    href={`#category-${tag.id}`}
                    className="rounded-full border border-amber-300 bg-white font-bold text-stone-900 hover:bg-amber-100"
                  >
                    <span>{tag.label}</span>
                    <span className="text-xs text-primary-accent">
                      {bills.length}件
                    </span>
                  </a>
                ))}
              </div>
            </div>
            <p className="mt-2 text-xs text-stone-600">
              最新の掲載会期の議案を、主な目的ごとに分類しています。
            </p>
          </nav>
        )}
        <div className="my-5">
          <BillSearchOverlay
            tags={countTagChipItems(councilCategories(tags), suggestions)}
            bills={suggestions}
          />
        </div>
        {verified ? (
          <CouncilCards bills={verified} tags={tags} />
        ) : (
          latest && (
            <p>
              議案を読み込めませんでした。上の会期リンクからご確認ください。
            </p>
          )
        )}
        <div className="mt-6">
          <ComingSoonSection bills={planned} />
        </div>
      </Container>
      {directory && directory.length > 1 && (
        <Container className="bg-mirai-surface-muted py-7">
          <PastSessionList sessions={directory.slice(1)} heading="過去の議案" />
        </Container>
      )}
      <Container>
        <About />
        <BillDisclaimer />
      </Container>
    </>
  );
}
