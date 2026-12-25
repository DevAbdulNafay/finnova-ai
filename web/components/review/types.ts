import type { MetricView, SpanView, Violation } from "@/lib/api";

/** Live, per-claim state the Review page edits in memory, seeded from the API. */
export interface ClaimState {
  id: string;
  text: string;
  spans: SpanView[];
  status: string;
  findingIds: string[];
  metricIds: string[];
}

export type MetricMap = Record<string, MetricView>;

/** Per-claim verifier violations, set from a 422 edit and cleared on a clean edit. */
export type ViolationMap = Record<string, Violation[]>;
