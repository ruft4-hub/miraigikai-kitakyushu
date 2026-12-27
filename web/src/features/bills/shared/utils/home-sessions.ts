// 会期一覧の開始日降順を保つ。定例会がまだなければ公開中の臨時会をまとめる。
export function homeSessions<
  T extends {
    session: { session_type: string | null; is_sample: boolean };
    billCount: number;
  },
>(directory: readonly T[]) {
  const entries = directory.filter(
    ({ session, billCount }) => !session.is_sample && billCount > 0
  );
  const boundary = entries.findIndex(
    ({ session }) => session.session_type === "regular"
  );
  const end = boundary < 0 ? entries.length : boundary + 1;
  return { current: entries.slice(0, end), past: entries.slice(end) };
}
