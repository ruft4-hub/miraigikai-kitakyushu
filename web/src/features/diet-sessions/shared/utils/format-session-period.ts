import { formatUiDate } from "@/lib/utils/date";
export function formatSessionPeriod(startDate: string, endDate: string) {
  const start = formatUiDate(startDate);
  const end = formatUiDate(endDate);
  return start && end ? ([start, end] as const) : null;
}
