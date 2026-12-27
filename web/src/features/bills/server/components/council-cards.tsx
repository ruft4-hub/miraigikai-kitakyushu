import { ChevronRight, Flame } from "lucide-react";
import Link from "next/link";
import { routes } from "@/lib/routes";
import { formatDateWithDots } from "@/lib/utils/date";
import { MoreCouncilCards } from "../../client/components/more-council-cards";
import type { BillTag } from "../../shared/types";
import { councilGroups } from "../../shared/utils/council-groups";
import type { CouncilCard } from "../loaders/get-council-cards";

type Card = CouncilCard & { sessionName?: string };
type Props = { bills: Card[]; tags: BillTag[]; featured: Card[] };
export function CouncilCards({ bills, tags, featured }: Props) {
  const groups = councilGroups(tags, bills);

  function list(items: Card[], category?: BillTag) {
    return items.map((b) => {
      const date = b.decisionDate || b.submitted;
      return (
        <Link
          key={b.id}
          href={routes.billDetail(b.id)}
          prefetch={false}
          className="block rounded-2xl border border-stone-300 bg-white p-4 text-stone-900 shadow-sm transition-colors hover:border-primary-accent focus-visible:outline-2 focus-visible:outline-offset-2 sm:p-5"
        >
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
            {b.featured && (
              <span className="rounded-md bg-amber-200 px-2 py-1 font-bold">
                注目
              </span>
            )}
            {category && b.sessionName && (
              <span className="text-stone-600">{b.sessionName}</span>
            )}
            <span className="font-medium">{b.number}</span>
            {b.decided && (
              <span className="rounded-md border border-stone-300 px-2 py-0.5 font-bold">
                {b.result || "議決済み"}
              </span>
            )}
            {date && (
              <span className="text-stone-600">
                {b.decisionDate ? "議決日" : "提出日"}{" "}
                {formatDateWithDots(date)}
              </span>
            )}
          </div>
          <h3 className="mt-2 flex items-center justify-between gap-2 text-lg font-bold leading-snug">
            {b.title}
            <ChevronRight
              className="size-5 shrink-0 text-primary-accent"
              aria-hidden
            />
          </h3>
          {b.summary && (
            <p
              className={
                b.featured
                  ? "mt-2 text-sm leading-relaxed text-stone-700"
                  : "mt-2 line-clamp-4 text-sm leading-relaxed text-stone-700"
              }
            >
              {b.summary}
            </p>
          )}
          <div className="mt-3 flex flex-wrap gap-1.5">
            {(category ? [category] : tags)
              .filter((t) => b.tagIds.includes(t.id))
              .map((t) => (
                <span
                  key={t.id}
                  className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-primary-accent"
                >
                  {t.label}
                </span>
              ))}
          </div>
        </Link>
      );
    });
  }
  return (
    <div className="space-y-8">
      {featured.length > 0 && (
        <section id="featured" className="space-y-3">
          <h2 className="flex items-center gap-1 text-xl font-bold">
            注目の議案{" "}
            <Flame
              aria-hidden
              className="size-5 fill-amber-400 text-orange-700"
            />
          </h2>
          {list(featured)}
        </section>
      )}
      {groups.map(({ tag, bills: items }) => (
        <section key={tag.id} id={`category-${tag.id}`} className="space-y-3">
          <h2 className="flex items-baseline gap-2 border-l-4 border-amber-500 pl-3 text-xl font-bold">
            {tag.label}
            <span className="whitespace-nowrap text-sm text-primary-accent">
              {items.length}件
            </span>
          </h2>
          {list(items.slice(0, 3), tag)}
          {items.length > 3 && (
            <MoreCouncilCards count={items.length - 3}>
              {list(items.slice(3), tag)}
            </MoreCouncilCards>
          )}
        </section>
      ))}
    </div>
  );
}
