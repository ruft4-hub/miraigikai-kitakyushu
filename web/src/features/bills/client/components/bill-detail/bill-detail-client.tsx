"use client";

import { PAID_AI_ENABLED } from "@/lib/ai/paid-ai-enabled";

import type { ReactNode } from "react";
import { useRef } from "react";
import type { DifficultyLevelEnum } from "@/features/bill-difficulty/shared/types";
import { TextSelectionWrapper } from "@/features/bills/client/components/text-selection-tooltip/text-selection-wrapper";
import {
  ChatButton,
  type ChatButtonRef,
} from "@/features/chat/client/components/chat-button";
import type { BillChatContext } from "../../../shared/types";

interface BillDetailClientProps {
  isDifficultyFallback: boolean;
  chatContext?: BillChatContext;
  currentDifficulty: DifficultyLevelEnum;
  hasInterviewConfig: boolean;
  children: ReactNode;
}

/**
 * 議案詳細のクライアントサイド機能を管理するコンポーネント
 *
 * 実装背景:
 * - テキスト選択からのAIチャット連携機能を提供
 * - Server Componentである BillDetailLayout から切り出すことで
 *   SSRを保持しつつクライアントサイド機能を実装
 */
export function BillDetailClient({
  isDifficultyFallback,
  chatContext,
  currentDifficulty,
  hasInterviewConfig,
  children,
}: BillDetailClientProps) {
  const chatButtonRef = useRef<ChatButtonRef>(null);

  const handleOpenChat = (selectedText: string) => {
    chatButtonRef.current?.openWithText(selectedText);
  };

  const content = (
    <>
      {isDifficultyFallback && (
        <p
          role="status"
          className="mb-4 rounded-lg border border-gray-200 bg-gray-50 p-3 text-sm text-gray-700"
        >
          詳細版は現在準備中です。通常版の情報を表示しています。
        </p>
      )}
      {children}
    </>
  );

  if (!PAID_AI_ENABLED) return content;

  return (
    <>
      <TextSelectionWrapper onOpenChat={handleOpenChat}>
        {content}
      </TextSelectionWrapper>

      {/* チャット機能 */}
      <ChatButton
        ref={chatButtonRef}
        billContext={chatContext}
        hasInterviewConfig={hasInterviewConfig}
        difficultyLevel={currentDifficulty}
      />
    </>
  );
}
