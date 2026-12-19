"use client";

import {
  type ReactNode,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

export function MoreCouncilCards({
  count,
  children,
}: {
  count: number;
  children: ReactNode;
}) {
  const [expanded, setExpanded] = useState(false);
  const id = useId();
  const cards = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const interacted = useRef(false);

  useLayoutEffect(() => {
    if (!interacted.current) return;
    if (expanded) {
      // ボタンが末尾へ移るため、次のTab操作は追加カードから始める。
      cards.current?.focus({ preventScroll: true });
    } else {
      button.current?.focus({ preventScroll: true });
      button.current?.scrollIntoView({ block: "center", behavior: "instant" });
    }
  }, [expanded]);

  return (
    <div className="flex flex-col gap-3">
      <div
        id={id}
        ref={cards}
        tabIndex={-1}
        hidden={!expanded}
        className="space-y-3"
      >
        {children}
      </div>
      <button
        type="button"
        ref={button}
        aria-controls={id}
        aria-expanded={expanded}
        onClick={() => {
          interacted.current = true;
          setExpanded((open) => !open);
        }}
        className="cursor-pointer rounded-xl border border-amber-300 bg-white px-4 py-3 text-center text-sm font-bold text-primary-accent"
      >
        {expanded ? "▲ 閉じる" : `▼ もっと見る（残り${count}件）`}
      </button>
    </div>
  );
}
