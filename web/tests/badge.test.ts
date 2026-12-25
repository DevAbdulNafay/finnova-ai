import { describe, expect, it } from "vitest";

import { deriveBadge } from "@/lib/badge";
import type { MemoView } from "@/lib/api";

function memo(overrides: Partial<MemoView>): MemoView {
  return {
    version: 1,
    claims: [],
    going_well_present: false,
    meta: { replay: false },
    verification_report: {
      attempts: [{ index: 0, figures_found: 6, figures_verified: 6, violations: [] }],
      dropped_claim_ids: [],
      final_pass: true,
      figures_total: 6,
      figures_verified_first_try: 6,
      figures_verified_final: 6,
    },
    dropped_claim_ids: [],
    overrides: [],
    ...overrides,
  } as MemoView;
}

describe("deriveBadge", () => {
  it("clean when one pass verified every figure", () => {
    const badge = deriveBadge(memo({}), ["verified", "verified"]);
    expect(badge.key).toBe("clean");
    expect(badge.vars).toEqual({ verified: 6, total: 6 });
    expect(badge.tone).toBe("verified");
  });

  it("retried when more than one attempt ran", () => {
    const badge = deriveBadge(
      memo({
        verification_report: {
          attempts: [
            { index: 0, figures_found: 6, figures_verified: 5, violations: [{}] },
            { index: 1, figures_found: 6, figures_verified: 6, violations: [] },
          ],
          dropped_claim_ids: [],
          final_pass: true,
          figures_total: 6,
          figures_verified_first_try: 5,
          figures_verified_final: 6,
        },
      }),
      ["verified"],
    );
    expect(badge.key).toBe("retried");
    expect(badge.vars).toMatchObject({ retries: 1, verified: 6, total: 6 });
  });

  it("removed when a claim was dropped", () => {
    const badge = deriveBadge(memo({ dropped_claim_ids: ["leaks[1]"] }), ["verified"]);
    expect(badge.key).toBe("removed");
    expect(badge.vars).toEqual({ dropped: 1 });
    expect(badge.tone).toBe("caution");
  });

  it("edited_override when an override is recorded", () => {
    const badge = deriveBadge(memo({ overrides: [{ claim_id: "headline", note: "ok" }] }), ["override"]);
    expect(badge.key).toBe("edited_override");
    expect(badge.vars).toEqual({ overrides: 1 });
  });

  it("edited_verified when a claim was edited and verified", () => {
    const badge = deriveBadge(memo({}), ["verified", "edited_verified"]);
    expect(badge.key).toBe("edited_verified");
    expect(badge.tone).toBe("edited");
  });

  it("replay takes precedence and reads neutral", () => {
    const badge = deriveBadge(memo({ meta: { replay: true }, dropped_claim_ids: ["x"] }), ["verified"]);
    expect(badge.key).toBe("replay");
    expect(badge.tone).toBe("neutral");
  });
});
