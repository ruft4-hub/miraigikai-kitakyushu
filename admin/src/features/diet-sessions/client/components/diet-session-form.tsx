"use client";

import { useRouter } from "next/navigation";
import type { FormEvent } from "react";
import { useId, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createDietSession } from "../../server/actions/create-diet-session";
import type { DietSession } from "../../shared/types";

export function DietSessionForm() {
  const router = useRouter();
  const nameId = useId();
  const slugId = useId();
  const shugiinUrlId = useId();
  const startDateId = useId();
  const endDateId = useId();
  const sessionTypeId = useId();
  const sourceUrlId = useId();
  const isSampleId = useId();

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [shugiinUrl, setShugiinUrl] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [sessionType, setSessionType] =
    useState<DietSession["session_type"]>(null);
  const [sourceUrl, setSourceUrl] = useState("");
  const [isSample, setIsSample] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();

    if (!name.trim()) {
      toast.error("会期名称を入力してください");
      return;
    }

    if (!startDate) {
      toast.error("開始日を入力してください");
      return;
    }

    if (!endDate) {
      toast.error("終了日を入力してください");
      return;
    }

    setIsSubmitting(true);

    try {
      const result = await createDietSession({
        name,
        slug: slug || null,
        shugiin_url: shugiinUrl || null,
        session_type: sessionType,
        source_url: sourceUrl || null,
        is_sample: isSample,
        start_date: startDate,
        end_date: endDate,
      });

      if (result.error) {
        toast.error(result.error);
      } else {
        toast.success("会期を作成しました");
        setName("");
        setSlug("");
        setShugiinUrl("");
        setStartDate("");
        setEndDate("");
        setSessionType(null);
        setSourceUrl("");
        setIsSample(true);
        router.refresh();
      }
    } catch (error) {
      console.error("Create diet session error:", error);
      toast.error("会期の作成に失敗しました");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-2">
          <Label htmlFor={nameId}>会期名称</Label>
          <Input
            id={nameId}
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="例: 令和8年9月定例会"
            disabled={isSubmitting}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor={slugId}>スラッグ（URL用）</Label>
          <Input
            id={slugId}
            type="text"
            value={slug}
            onChange={(e) => setSlug(e.target.value)}
            placeholder="例: 2026-09-regular"
            disabled={isSubmitting}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor={startDateId}>開始日</Label>
          <Input
            id={startDateId}
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            disabled={isSubmitting}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor={endDateId}>終了日</Label>
          <Input
            id={endDateId}
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            disabled={isSubmitting}
          />
        </div>
      </div>
      <div className="space-y-2">
        <Label htmlFor={sessionTypeId}>会期区分</Label>
        <select
          id={sessionTypeId}
          className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
          value={sessionType ?? ""}
          onChange={(e) => {
            const value = e.target.value;
            setSessionType(
              value === "regular" || value === "extraordinary" ? value : null
            );
          }}
          disabled={isSubmitting}
          required={!isSample}
        >
          <option value="">未設定</option>
          <option value="regular">定例会</option>
          <option value="extraordinary">臨時会</option>
        </select>
      </div>

      <div className="space-y-2">
        <Label htmlFor={sourceUrlId}>公式情報源URL</Label>
        <Input
          id={sourceUrlId}
          type="url"
          value={sourceUrl}
          onChange={(e) => setSourceUrl(e.target.value)}
          disabled={isSubmitting}
          required={!isSample}
        />
      </div>

      <div className="flex items-center gap-2">
        <input
          id={isSampleId}
          type="checkbox"
          checked={isSample}
          onChange={(e) => setIsSample(e.target.checked)}
          disabled={isSubmitting}
        />
        <Label htmlFor={isSampleId}>サンプルデータ</Label>
      </div>
      <p className="text-sm text-muted-foreground">
        実データには会期区分と公式情報源URLが必要です。
      </p>

      <div className="space-y-2">
        <Label htmlFor={shugiinUrlId}>衆議院URL（従来データ用）</Label>
        <Input
          id={shugiinUrlId}
          type="url"
          value={shugiinUrl}
          onChange={(e) => setShugiinUrl(e.target.value)}
          placeholder="https://www.shugiin.go.jp/..."
          disabled={isSubmitting}
        />
      </div>
      <div className="flex justify-end">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "追加中..." : "追加"}
        </Button>
      </div>
    </form>
  );
}
