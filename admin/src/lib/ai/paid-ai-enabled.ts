/**
 * 北九州市版の管理者向け有料AI機能を制御する。
 * 追加費用を発生させないため、初期値は無効。
 */
export const PAID_AI_ENABLED: boolean = false;

export function paidAiDisabledResponse(): Response {
  return Response.json(
    { error: "AI機能は現在無効です。" },
    { status: 503 }
  );
}
