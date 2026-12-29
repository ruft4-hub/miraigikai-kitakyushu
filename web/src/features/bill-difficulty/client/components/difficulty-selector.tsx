"use client";

import type { CSSProperties } from "react";
import { useId, useState } from "react";
import { Switch } from "@/components/ui/switch";
import { setDifficultyLevel } from "../../server/actions/set-difficulty-level";
import type { DifficultyLevelEnum } from "../../shared/types";

interface DifficultySelectorProps {
  currentLevel: DifficultyLevelEnum;
  labelStyle?: CSSProperties;
}

export function DifficultySelector({
  currentLevel,
  labelStyle,
}: DifficultySelectorProps) {
  const [selectedLevel, setSelectedLevel] =
    useState<DifficultyLevelEnum>(currentLevel);
  const uniqueId = useId();
  const [isChanging, setIsChanging] = useState(false);

  const handleToggle = async (checked: boolean) => {
    const newLevel = checked ? "hard" : "normal";
    setIsChanging(true);
    setSelectedLevel(newLevel);

    try {
      await setDifficultyLevel(newLevel);

      // アンカーへの再移動を防ぐ。検索条件・履歴のエントリーは保持する。
      const url = new URL(window.location.href);
      url.searchParams.delete("difficulty");
      url.hash = "";
      window.history.replaceState(window.history.state, "", url);
      window.scrollTo({ top: 0, left: 0, behavior: "instant" });
      window.location.reload();
    } catch (error) {
      console.error("Failed to update difficulty level:", error);
      // エラーの場合は元に戻す
      setSelectedLevel(currentLevel);
    } finally {
      setIsChanging(false);
    }
  };

  return (
    <div className="flex min-h-11 items-center gap-1.5 sm:gap-2">
      <label
        htmlFor={`${uniqueId}-difficulty-toggle`}
        className="flex min-h-11 cursor-pointer items-center whitespace-nowrap text-sm font-bold"
        style={labelStyle}
      >
        <span className="hidden md:inline-block">説明をもっと</span>
        詳しく
      </label>
      <Switch
        className="relative data-[state=checked]:bg-primary-accent after:absolute after:-inset-y-2.5 after:inset-x-0"
        id={`${uniqueId}-difficulty-toggle`}
        checked={selectedLevel === "hard"}
        onCheckedChange={handleToggle}
        disabled={isChanging}
        aria-label="説明をもっと詳しく"
      />
    </div>
  );
}
