import type { SpanView } from "./api";

/**
 * Memo structure helpers. Claim ids carry their position in the memo
 * (`headline`, `leaks[0]`, `cash_outlook`, `actions[0]`, `going_well`) — see
 * client_translator/verify/report.ordered_claims — so the section each claim
 * belongs to is read from its id. No number or figure logic lives here.
 */

export type SectionKey = "headline" | "leaks" | "cash" | "actions" | "going_well";

export const SECTION_ORDER: SectionKey[] = ["headline", "leaks", "cash", "actions", "going_well"];

export function sectionOf(claimId: string): SectionKey {
  if (claimId.startsWith("leaks")) return "leaks";
  if (claimId.startsWith("actions")) return "actions";
  if (claimId === "cash_outlook") return "cash";
  if (claimId === "going_well") return "going_well";
  return "headline";
}

export interface Section<C> {
  key: SectionKey;
  claims: C[];
}

/** Group any claim-like objects (needs only an `id`) into memo sections, in order. */
export function groupClaims<C extends { id: string }>(claims: C[]): Section<C>[] {
  const buckets = new Map<SectionKey, C[]>();
  for (const claim of claims) {
    const key = sectionOf(claim.id);
    const bucket = buckets.get(key) ?? [];
    bucket.push(claim);
    buckets.set(key, bucket);
  }
  return SECTION_ORDER.filter((key) => buckets.has(key)).map((key) => ({
    key,
    claims: buckets.get(key) ?? [],
  }));
}

export interface Segment {
  text: string;
  /** The metric id when this segment is a verified figure (a source chip). */
  metricId: string | null;
}

/**
 * Split claim text into plain and chip segments using the match spans the API
 * returned. Figures become chips; everything else is plain text. The text is
 * never altered — segments concatenate back to the original string.
 */
export function splitSpans(text: string, spans: SpanView[]): Segment[] {
  const sorted = [...spans]
    .filter((span) => span.start >= 0 && span.end <= text.length && span.start < span.end)
    .sort((a, b) => a.start - b.start);

  const segments: Segment[] = [];
  let cursor = 0;
  for (const span of sorted) {
    if (span.start < cursor) continue; // skip overlapping spans
    if (span.start > cursor) {
      segments.push({ text: text.slice(cursor, span.start), metricId: null });
    }
    segments.push({ text: text.slice(span.start, span.end), metricId: span.metric_id });
    cursor = span.end;
  }
  if (cursor < text.length) {
    segments.push({ text: text.slice(cursor), metricId: null });
  }
  return segments;
}
