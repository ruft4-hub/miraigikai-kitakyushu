"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { PAID_AI_ENABLED } from "@/lib/ai/paid-ai-enabled";
import { isInterviewSection, isMainPage } from "@/lib/page-layout-utils";
import { cn } from "@/lib/utils";

interface MainLayoutProps {
  children: ReactNode;
}

export function MainLayout({ children }: MainLayoutProps) {
  const pathname = usePathname();
  const useSidebarLayout = PAID_AI_ENABLED && isMainPage(pathname);
  const isInterview = isInterviewSection(pathname);

  return (
    <div
      id="page-top"
      className={cn(
        // モバイルは余白なし（ヒーロー/サムネイルを画面最上部に表示）、md以上で固定
        // ヘッダー分の上余白を確保する。パンくずを持つページは各ページ側で
        // モバイル時の上余白（pt-24 md:pt-0）を付与してヘッダー埋もれを回避する。
        "relative max-w-[700px] mx-auto md:mt-24 pt-[var(--council-extra,0px)]",
        // インタビューページ以外ではshadowを表示
        !isInterview && "sm:shadow-lg",
        // TOP・法案一覧・法案詳細のみ、チャットサイドバー用のオフセット
        useSidebarLayout && "pc:mr-[500px] xl:ml-[calc(calc(100vw-1180px)/2)]"
      )}
    >
      {children}
    </div>
  );
}
