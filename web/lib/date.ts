/**
 * Month-label formatting for the memo period line ("Based on reports through
 * Oct 2026"). A month name is a date label, not a financial figure, so rendering
 * it in the web app does not breach the "web never formats a figure" invariant —
 * no currency, percentage, or computed value is ever formatted here.
 */

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

/** "2026-10" -> "Oct 2026". Returns the input unchanged if it is not YYYY-MM. */
export function monthLabel(month: string): string {
  const match = /^(\d{4})-(\d{2})$/.exec(month);
  if (!match) return month;
  const year = match[1];
  const index = Number(match[2]) - 1;
  if (index < 0 || index > 11) return month;
  return `${MONTHS[index]} ${year}`;
}
