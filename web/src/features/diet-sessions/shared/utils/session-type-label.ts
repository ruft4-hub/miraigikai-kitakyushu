import type { DietSession } from "../types";

export function additionalSessionType(
  session: Pick<DietSession, "name" | "session_type">
) {
  if (!session.session_type) return null;
  const label = session.session_type === "regular" ? "定例会" : "臨時会";
  return session.name.includes(label) ? null : label;
}
