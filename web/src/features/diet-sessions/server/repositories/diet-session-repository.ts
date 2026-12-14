import "server-only";
import { createAdminClient } from "@mirai-gikai/supabase";
import { getVisibleSampleFlags } from "@/lib/sample-data-visibility";
import type { DietSession, SluggedDietSession } from "../../shared/types";

/**
 * アクティブな国会会期を取得
 */
export async function findActiveDietSession(): Promise<DietSession | null> {
  const supabase = createAdminClient();

  const { data, error } = await supabase
    .from("diet_sessions")
    .select("*")
    .in("is_sample", getVisibleSampleFlags())
    .eq("is_active", true)
    .maybeSingle();

  if (error) {
    console.error("Failed to fetch active diet session:", error);
    return null;
  }

  return data;
}

/**
 * 指定日時点で開催中の国会会期を取得
 */
export async function findCurrentDietSession(
  targetDate: string
): Promise<DietSession | null> {
  const supabase = createAdminClient();

  const { data, error } = await supabase
    .from("diet_sessions")
    .select("*")
    .in("is_sample", getVisibleSampleFlags())
    .lte("start_date", targetDate)
    .gte("end_date", targetDate)
    .order("start_date", { ascending: false })
    .limit(1)
    .maybeSingle();

  if (error) {
    console.error("Failed to fetch current diet session:", error);
    return null;
  }

  return data;
}

/**
 * slugで国会会期を取得
 */
export async function findDietSessionBySlug(
  slug: string
): Promise<DietSession | null> {
  const supabase = createAdminClient();

  const { data, error } = await supabase
    .from("diet_sessions")
    .select("*")
    .in("is_sample", getVisibleSampleFlags())
    .eq("slug", slug)
    .maybeSingle();

  if (error) {
    console.error("Failed to fetch diet session by slug:", error);
    return null;
  }

  return data;
}

/**
 * 指定日より前の直近の国会会期を取得
 */
export async function findPreviousDietSession(
  beforeStartDate: string
): Promise<DietSession | null> {
  const supabase = createAdminClient();

  const { data, error } = await supabase
    .from("diet_sessions")
    .select("*")
    .in("is_sample", getVisibleSampleFlags())
    .lt("start_date", beforeStartDate)
    .order("start_date", { ascending: false })
    .limit(1)
    .maybeSingle();

  if (error) {
    console.error("Failed to fetch previous diet session:", error);
    return null;
  }

  return data;
}

/**
 * 指定日より前に閉会した直近の会期を返す。
 *
 * 閉会中のトップページで「どの会期が終わったか」を出すために使う。
 * `findPreviousDietSession` はアクティブ会期の開始日を基準に「その前」を返すので、
 * 閉会中（アクティブ会期が無い、または日付が範囲外）の用途には合わない。
 */
export async function findLatestClosedDietSession(
  onDate: string
): Promise<DietSession | null> {
  const supabase = createAdminClient();

  const { data, error } = await supabase
    .from("diet_sessions")
    .select("*")
    .in("is_sample", getVisibleSampleFlags())
    .lt("end_date", onDate)
    .order("end_date", { ascending: false })
    .limit(1)
    .maybeSingle();

  if (error) {
    // 同ファイルの他の取得関数と同じく、失敗はカードを出さないだけに留める。
    // トップページ全体を500にするほどの情報ではない。
    console.error("Failed to fetch latest closed diet session:", error);
    return null;
  }
  return data;
}

/**
 * 指定日より前に始まった会期を新しい順にすべて取得する。
 *
 * トップページの「過去の会期一覧」用。一覧からリンクするため slug のない会期は除く。
 */
export async function findDietSessionsBefore(
  beforeDate: string,
  dateColumn: "start_date" | "end_date" = "start_date"
): Promise<SluggedDietSession[]> {
  const supabase = createAdminClient();

  const { data, error } = await supabase
    .from("diet_sessions")
    .select("*")
    .in("is_sample", getVisibleSampleFlags())
    .lt(dateColumn, beforeDate)
    .not("slug", "is", null)
    .order("start_date", { ascending: false });

  // 空配列で返すとキャッシュに載って固定されるため、呼び出し側（キャッシュの外）で扱う
  if (error) {
    throw new Error(`Failed to fetch past diet sessions: ${error.message}`);
  }

  // クエリで除外済みだが、slug を non-null に型で絞るために filter する
  return data.filter((s): s is SluggedDietSession => s.slug !== null);
}

/** 公開一覧用。slugの規則はAdminのvalidateSlugと合わせる。 */
export async function findLinkableDietSessions() {
  const { data, error } = await createAdminClient()
    .from("diet_sessions")
    .select("id,name,slug,start_date,end_date,session_type,is_sample")
    .in("is_sample", getVisibleSampleFlags())
    .not("slug", "is", null)
    .order("start_date", { ascending: false })
    .order("slug", { ascending: true });
  if (error) throw error;
  return data.filter(
    (session): session is typeof session & { slug: string } =>
      session.slug !== null && /^[a-z0-9-]+$/.test(session.slug)
  );
}
