import { formatSessionPeriod } from "./utils/format-session-period";

export function SessionPeriod({
  session,
}: {
  session: { start_date: string; end_date: string };
}) {
  const dates = formatSessionPeriod(session.start_date, session.end_date);
  if (!dates) return null;
  return (
    <span className="tabular-nums">
      <time className="whitespace-nowrap" dateTime={session.start_date}>
        {dates[0]}
      </time>
      <wbr />
      <span className="whitespace-nowrap">
        <span aria-hidden="true">{" 〜 "}</span>
        <span className="sr-only">から</span>
        <time dateTime={session.end_date}>{dates[1]}</time>
        <span className="sr-only">まで</span>
      </span>
    </span>
  );
}
