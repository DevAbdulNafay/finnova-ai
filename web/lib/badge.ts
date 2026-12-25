import type { MemoView } from "./api";

/**
 * Verification-badge state (docs/UI_SPEC.md section 5). Pure logic so it can be
 * unit-tested without a DOM. The web app decides nothing about the numbers here:
 * it only picks which API-provided fact to show, from the verification report the
 * API computed. `key` is a copy key under `ui.badge`; `vars` fills its placeholders.
 */

export type BadgeTone = "verified" | "edited" | "caution" | "neutral";

export interface BadgeState {
  key: "clean" | "retried" | "removed" | "replay" | "edited_verified" | "edited_override";
  vars: Record<string, number>;
  tone: BadgeTone;
  icon: string;
}

export function deriveBadge(memo: MemoView, claimStatuses: string[]): BadgeState {
  const report = memo.verification_report as {
    attempts?: unknown[];
    figures_total?: number;
    figures_verified_final?: number;
  };
  const verified = report.figures_verified_final ?? 0;
  const total = report.figures_total ?? 0;
  const retries = Math.max((report.attempts?.length ?? 1) - 1, 0);
  const dropped = memo.dropped_claim_ids.length;
  const overrides = claimStatuses.filter((status) => status === "override").length;
  const edited = claimStatuses.some((status) => status === "edited_verified");

  const replay = Boolean((memo.meta as { replay?: boolean }).replay);
  if (replay) {
    return { key: "replay", vars: {}, tone: "neutral", icon: "↺" };
  }
  if (overrides > 0) {
    return { key: "edited_override", vars: { overrides }, tone: "caution", icon: "!" };
  }
  if (edited) {
    return { key: "edited_verified", vars: {}, tone: "edited", icon: "✓" };
  }
  if (dropped > 0) {
    return { key: "removed", vars: { dropped }, tone: "caution", icon: "!" };
  }
  if (retries > 0) {
    return { key: "retried", vars: { retries, verified, total }, tone: "verified", icon: "✓" };
  }
  return { key: "clean", vars: { verified, total }, tone: "verified", icon: "✓" };
}
