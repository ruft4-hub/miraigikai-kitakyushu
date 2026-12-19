"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import { DifficultySelector } from "@/features/bill-difficulty/client/components/difficulty-selector";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { InterviewHeaderActions } from "@/features/interview-session/client/components/interview-header-actions";
import { sendDifficultyStateEvent } from "@/lib/analytics/preference-state-events";
import { useOnPageView } from "@/lib/analytics/use-on-page-view";
import { isInterviewPage, isMainPage } from "@/lib/page-layout-utils";
import { routes } from "@/lib/routes";
import { HamburgerMenu } from "./hamburger-menu";

interface HeaderClientProps {
  difficultyLevel: DifficultyLevelEnum;
}

export function HeaderClient({ difficultyLevel }: HeaderClientProps) {
  const pathname = usePathname();
  const showDifficultySelector =
    isMainPage(pathname) || /^\/kokkai\/[^/]+\/bills$/.test(pathname);
  const header = useRef<HTMLElement>(null);
  useEffect(() => {
    const node = header.current;
    if (!node) return;
    const update = () =>
      document.documentElement.style.setProperty(
        "--council-extra",
        `${Math.max(0, node.offsetHeight - 64)}px`
      );
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(update);
    observer.observe(node);
    update();
    return () => {
      observer.disconnect();
      document.documentElement.style.removeProperty("--council-extra");
    };
  }, []);
  const showInterviewActions = isInterviewPage(pathname);

  // Headerは1ページに1つだけ常時マウントされるため、
  // ここで難易度設定をページ表示のたびにGAへ送る
  // (DifficultySelectorはmarkdown埋め込み等で複数箇所に
  //  同時マウントされ得るため、送信元には適さない)
  useOnPageView(() => sendDifficultyStateEvent(difficultyLevel));

  return (
    <header
      ref={header}
      className="px-2 sm:px-3 fixed top-3 sm:top-4 left-0 right-0 z-40 max-w-[1440px] mx-auto"
    >
      <div className="rounded-2xl bg-white shadow-sm mx-auto px-1 min-[375px]:px-3 sm:px-6 lg:px-8">
        <div className="flex min-h-16 flex-wrap justify-between items-center gap-x-2 py-1">
          {/* Logo / Site Title */}
          <div className="flex items-center">
            <Link
              href={routes.home()}
              className="flex items-center gap-1 sm:gap-2"
              aria-label="ホーム"
            >
              <Image
                src="/img/logo.svg"
                alt="みらい議会"
                className="w-6 min-[375px]:w-8 sm:w-[42px]"
                width={42}
                height={36}
              />
              <span className="flex flex-wrap items-baseline font-extrabold leading-tight">
                <span className="whitespace-nowrap text-[0.8125rem] min-[375px]:text-base sm:text-lg">
                  みらい議会
                </span>
                <span className="whitespace-nowrap text-xs font-bold min-[375px]:text-sm">
                  ＠北九州市
                </span>
              </span>
            </Link>
          </div>

          {/* Navigation */}
          <nav
            className="ml-auto flex shrink-0 items-center gap-1 whitespace-nowrap sm:gap-2"
            aria-label="補助ナビゲーション"
          >
            {showDifficultySelector && (
              <DifficultySelector currentLevel={difficultyLevel} />
            )}
            {showInterviewActions && <InterviewHeaderActions />}
            <HamburgerMenu />
          </nav>
        </div>
      </div>
    </header>
  );
}
