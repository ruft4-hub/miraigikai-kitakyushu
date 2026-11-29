"use client";

import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { env } from "@/lib/env";
import { deleteDietSession } from "../../server/actions/delete-diet-session";
import { setActiveDietSession } from "../../server/actions/set-active-diet-session";
import { updateDietSession } from "../../server/actions/update-diet-session";
import type { DietSession } from "../../shared/types";
import { validateSessionMetadata } from "../../shared/utils/validate-session-metadata";

type DietSessionItemProps = {
  session: DietSession;
};

export function DietSessionItem({ session }: DietSessionItemProps) {
  const router = useRouter();
  const [isEditing, setIsEditing] = useState(false);
  const [editName, setEditName] = useState(session.name);
  const [editSlug, setEditSlug] = useState(session.slug ?? "");
  const [editShugiinUrl, setEditShugiinUrl] = useState(
    session.shugiin_url ?? ""
  );
  const [editStartDate, setEditStartDate] = useState(session.start_date);
  const [editEndDate, setEditEndDate] = useState(session.end_date);
  const [editSessionType, setEditSessionType] = useState<
    DietSession["session_type"]
  >(session.session_type);
  const [editSourceUrl, setEditSourceUrl] = useState(session.source_url ?? "");
  const [editIsSample, setEditIsSample] = useState(session.is_sample);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleUpdate = async () => {
    if (!editName.trim()) {
      toast.error("会期名称を入力してください");
      return;
    }

    if (!editStartDate) {
      toast.error("開始日を入力してください");
      return;
    }

    if (!editEndDate) {
      toast.error("終了日を入力してください");
      return;
    }

    // 変更がない場合は編集モードを終了
    if (
      editName === session.name &&
      editSlug === (session.slug ?? "") &&
      editShugiinUrl === (session.shugiin_url ?? "") &&
      editStartDate === session.start_date &&
      editEndDate === session.end_date &&
      editSessionType === session.session_type &&
      editSourceUrl === (session.source_url ?? "") &&
      editIsSample === session.is_sample
    ) {
      setIsEditing(false);
      return;
    }

    setIsSubmitting(true);

    try {
      const result = await updateDietSession({
        id: session.id,
        name: editName,
        slug: editSlug || null,
        shugiin_url: editShugiinUrl || null,
        session_type: editSessionType,
        source_url: editSourceUrl || null,
        is_sample: editIsSample,
        start_date: editStartDate,
        end_date: editEndDate,
      });

      if (result.error) {
        toast.error(result.error);
      } else {
        toast.success("会期を更新しました");
        router.refresh();
        setIsEditing(false);
      }
    } catch (error) {
      console.error("Update diet session error:", error);
      toast.error("会期の更新に失敗しました");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async () => {
    setIsSubmitting(true);

    try {
      const result = await deleteDietSession({ id: session.id });

      if (result.error) {
        toast.error(result.error);
      } else {
        toast.success("会期を削除しました");
      }
    } catch (error) {
      console.error("Delete diet session error:", error);
      toast.error("会期の削除に失敗しました");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCancel = () => {
    setEditName(session.name);
    setEditSlug(session.slug ?? "");
    setEditShugiinUrl(session.shugiin_url ?? "");
    setEditStartDate(session.start_date);
    setEditEndDate(session.end_date);
    setEditSessionType(session.session_type);
    setEditSourceUrl(session.source_url ?? "");
    setEditIsSample(session.is_sample);
    setIsEditing(false);
  };

  const handleSetActive = async () => {
    setIsSubmitting(true);

    try {
      const result = await setActiveDietSession({ id: session.id });

      if (result.error) {
        toast.error(result.error);
      } else {
        toast.success(`「${session.name}」をアクティブな会期に設定しました`);
        router.refresh();
      }
    } catch (error) {
      console.error("Set active diet session error:", error);
      toast.error("アクティブ設定に失敗しました");
    } finally {
      setIsSubmitting(false);
    }
  };

  const getSafeUrl = (value: string | null) => {
    const error = validateSessionMetadata({
      session_type: null,
      source_url: value,
      is_sample: true,
    });
    return error ? null : value?.trim() || null;
  };

  const safeSourceUrl = getSafeUrl(session.source_url);
  const safeShugiinUrl = getSafeUrl(session.shugiin_url);

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString("ja-JP", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    });
  };

  return (
    <div className="flex flex-col gap-2 rounded-lg border p-4">
      <div className="flex items-center justify-between gap-4">
        {isEditing ? (
          <div className="flex-1 space-y-4">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <Input
                type="text"
                value={editName}
                onChange={(e) => setEditName(e.target.value)}
                placeholder="会期名称"
                disabled={isSubmitting}
              />
              <Input
                type="text"
                value={editSlug}
                onChange={(e) => setEditSlug(e.target.value)}
                placeholder="スラッグ（例: 2026-09-regular）"
                disabled={isSubmitting}
              />
              <Input
                type="date"
                value={editStartDate}
                onChange={(e) => setEditStartDate(e.target.value)}
                disabled={isSubmitting}
              />
              <Input
                type="date"
                value={editEndDate}
                onChange={(e) => setEditEndDate(e.target.value)}
                disabled={isSubmitting}
              />
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium">会期区分</p>
              <select
                aria-label="会期区分"
                className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                value={editSessionType ?? ""}
                onChange={(e) => {
                  const value = e.target.value;
                  setEditSessionType(
                    value === "regular" || value === "extraordinary"
                      ? value
                      : null
                  );
                }}
                disabled={isSubmitting}
              >
                <option value="">未設定</option>
                <option value="regular">定例会</option>
                <option value="extraordinary">臨時会</option>
              </select>
              <Input
                type="url"
                aria-label="公式情報源URL"
                placeholder="公式情報源URL"
                value={editSourceUrl}
                onChange={(e) => setEditSourceUrl(e.target.value)}
                disabled={isSubmitting}
              />
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={editIsSample}
                  onChange={(e) => setEditIsSample(e.target.checked)}
                  disabled={isSubmitting}
                />
                サンプルデータ
              </label>
              <p className="text-sm text-muted-foreground">
                実データには会期区分と公式情報源URLが必要です。
              </p>
            </div>
            <Input
              type="url"
              value={editShugiinUrl}
              onChange={(e) => setEditShugiinUrl(e.target.value)}
              placeholder="衆議院URL（https://www.shugiin.go.jp/...）"
              disabled={isSubmitting}
            />
          </div>
        ) : (
          <div className="flex-1">
            <div className="flex items-center gap-2 font-medium">
              {session.name}
              {session.session_type && (
                <Badge variant="default">
                  {session.session_type === "regular" ? "定例会" : "臨時会"}
                </Badge>
              )}
              {session.is_sample && <Badge variant="default">サンプル</Badge>}
              {session.is_active && (
                <Badge variant="default" className="bg-green-600">
                  アクティブ
                </Badge>
              )}
            </div>
            <div className="text-sm text-gray-500">
              {session.slug && (
                <Link
                  href={`${env.webUrl}/kokkai/${session.slug}/bills` as Route}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mr-2 text-blue-600 hover:underline"
                >
                  /{session.slug}
                </Link>
              )}
              {formatDate(session.start_date)} 〜 {formatDate(session.end_date)}
            </div>
            {safeSourceUrl && (
              <div className="text-sm text-gray-500 mt-1">
                <a
                  href={safeSourceUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-600 hover:underline"
                >
                  {session.is_sample
                    ? "参考リンク（サンプル） ↗"
                    : "公式情報源 ↗"}
                </a>
              </div>
            )}
            {safeShugiinUrl && (
              <div className="text-sm text-gray-500 mt-1">
                <a
                  href={safeShugiinUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-600 hover:underline"
                >
                  衆議院ページ ↗
                </a>
              </div>
            )}
          </div>
        )}

        <div className="flex items-center gap-2">
          {isEditing ? (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={handleCancel}
                disabled={isSubmitting}
              >
                キャンセル
              </Button>
              <Button size="sm" onClick={handleUpdate} disabled={isSubmitting}>
                {isSubmitting ? "保存中..." : "保存"}
              </Button>
            </>
          ) : (
            <>
              {!session.is_active && (
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={isSubmitting}
                      className="border-orange-500 text-orange-600 hover:bg-orange-50"
                    >
                      アクティブにする
                    </Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle className="text-orange-600">
                        アクティブな会期の変更
                      </AlertDialogTitle>
                      <AlertDialogDescription asChild>
                        <div className="space-y-2 text-sm text-muted-foreground">
                          <p>
                            「{session.name}
                            」をアクティブな会期に設定しますか？
                          </p>
                          <div className="mt-4 rounded-md border border-orange-200 bg-orange-50 p-3 text-orange-800">
                            <p className="font-semibold">
                              この操作はトップページに影響します
                            </p>
                            <ul className="mt-2 list-disc list-inside text-sm">
                              <li>
                                トップページに表示される議案が、この会期の議案に切り替わります
                              </li>
                              <li>
                                現在アクティブな会期は非アクティブになります
                              </li>
                              <li>
                                ユーザーがトップページで確認できる議案が変わります
                              </li>
                            </ul>
                          </div>
                        </div>
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>キャンセル</AlertDialogCancel>
                      <AlertDialogAction
                        onClick={handleSetActive}
                        className="bg-orange-600 hover:bg-orange-700"
                      >
                        アクティブにする
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              )}

              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  handleCancel();
                  setIsEditing(true);
                }}
                disabled={isSubmitting}
              >
                編集
              </Button>

              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button
                    variant="destructive"
                    size="sm"
                    disabled={isSubmitting}
                  >
                    削除
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>会期の削除</AlertDialogTitle>
                    <AlertDialogDescription>
                      この会期を削除しますか？この操作は取り消せません。
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>キャンセル</AlertDialogCancel>
                    <AlertDialogAction onClick={handleDelete}>
                      削除
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
