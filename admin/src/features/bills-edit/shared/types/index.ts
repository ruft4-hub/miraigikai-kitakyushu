import type { Database } from "@mirai-gikai/supabase";
import { z } from "zod";

// 既存の型を再利用
export type Bill = Database["public"]["Tables"]["bills"]["Row"];
export type BillUpdate = Database["public"]["Tables"]["bills"]["Update"];
export type BillInsert = Database["public"]["Tables"]["bills"]["Insert"];

// 公開ステータス型
export type BillPublishStatus = "draft" | "published" | "coming_soon";

// 共通のバリデーションスキーマ
const officialUrlSchema = z
  .string()
  .trim()
  .max(2048, "URLは2048文字以内で入力してください")
  .refine((value) => {
    if (value === "") return true;
    const lowerValue = value.toLowerCase();
    if (
      !lowerValue.startsWith("http://") &&
      !lowerValue.startsWith("https://")
    ) {
      return false;
    }

    try {
      const url = new URL(value);
      return (
        (url.protocol === "http:" || url.protocol === "https:") &&
        Boolean(url.hostname) &&
        !url.username &&
        !url.password
      );
    } catch {
      return false;
    }
  }, "有効なHTTP・HTTPSのURLを入力してください")
  .transform((value) => (value === "" ? null : value))
  .nullable()
  .optional();

const billBaseSchema = z.object({
  name: z
    .string()
    .min(1, "議案名は必須です")
    .max(200, "議案名は200文字以内で入力してください"),
  status: z.enum([
    "preparing",
    "introduced",
    "deliberating",
    "decided",
    "in_originating_house",
    "in_receiving_house",
    "enacted",
    "rejected",
  ]),
  originating_house: z.enum(["HR", "HC"]).nullable(),
  proposal_type: z
    .enum(["cabinet", "member", "mayor", "committee"])
    .nullable()
    .optional(),
  status_note: z
    .string()
    .max(500, "ステータス備考は500文字以内で入力してください")
    .nullable(),
  bill_number: z
    .string()
    .trim()
    .max(100, "議案番号は100文字以内で入力してください")
    .transform((value) => (value === "" ? null : value))
    .nullable()
    .optional(),
  proposer: z
    .string()
    .trim()
    .max(200, "提出者名は200文字以内で入力してください")
    .transform((value) => (value === "" ? null : value))
    .nullable()
    .optional(),
  source_url: officialUrlSchema,
  result_source_url: officialUrlSchema,
  is_sample: z.boolean().optional(),
  decision_result: z
    .string()
    .trim()
    .min(1, "議決結果を入力してください")
    .max(200, "議決結果は200文字以内で入力してください")
    .nullable()
    .optional(),
  decision_date: z
    .string()
    .refine((value) => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith("0000-")) {
        return false;
      }
      const date = new Date(`${value}T00:00:00Z`);
      return (
        !Number.isNaN(date.getTime()) &&
        date.toISOString().slice(0, 10) === value
      );
    }, "有効な議決日を入力してください")
    .nullable()
    .optional(),
  submitted_date: z
    .string()
    .refine(
      (val) => val === "" || /^\d{4}-\d{2}-\d{2}$/.test(val),
      "法案提出日は YYYY-MM-DD 形式で入力してください"
    )
    .optional(),
  thumbnail_url: z.string().nullable().optional(),
  share_thumbnail_url: z.string().nullable().optional(),
  shugiin_url: z
    .string()
    .transform((val) => (val === "" ? null : val))
    .nullable()
    .refine((val) => val === null || val.startsWith("http"), {
      message: "有効なURLを入力してください",
    })
    .optional(),
  is_featured: z.boolean(),
  is_review_completed: z.boolean(),
  article_kind: z.enum(["standard", "ai_generated"]).optional(),
  diet_session_id: z.string().uuid().nullable().optional(),
  slug: z
    .string()
    .max(200, "slugは200文字以内で入力してください")
    .transform((val) => (val === "" ? null : val))
    .nullable()
    .optional(),
  knowledge_source: z
    .string()
    .max(40_000, "ナレッジソースは40,000文字以内で入力してください")
    .optional(),
  use_knowledge_source_in_chat: z.boolean().optional(),
});

// 更新用スキーマ（既存）
export const billUpdateSchema = billBaseSchema;
export type BillUpdateInput = z.infer<typeof billUpdateSchema>;

// 新規作成用スキーマ
export const billCreateSchema = billBaseSchema;
export type BillCreateInput = z.infer<typeof billCreateSchema>;
