import { describe, expect, it } from "vitest";

import { groupClaims, sectionOf, splitSpans } from "@/lib/memo";
import type { ClaimView, SpanView } from "@/lib/api";

describe("splitSpans", () => {
  it("splits text into plain and chip segments without altering the text", () => {
    const text = "Rent was 22% of sales last quarter.";
    const spans: SpanView[] = [{ start: 9, end: 12, metric_id: "M32" }];
    const segments = splitSpans(text, spans);

    // Round-trips exactly to the original string (no formatting, no edits).
    expect(segments.map((s) => s.text).join("")).toBe(text);
    // The figure is the only chip and carries its metric id.
    const chips = segments.filter((s) => s.metricId !== null);
    expect(chips).toHaveLength(1);
    expect(chips[0]).toEqual({ text: "22%", metricId: "M32" });
  });

  it("drops out-of-range and overlapping spans", () => {
    const text = "Cash is fine.";
    const spans: SpanView[] = [
      { start: 0, end: 4, metric_id: "A" },
      { start: 2, end: 6, metric_id: "B" }, // overlaps A, skipped
      { start: 50, end: 60, metric_id: "C" }, // out of range, skipped
    ];
    const segments = splitSpans(text, spans);
    expect(segments.map((s) => s.text).join("")).toBe(text);
    expect(segments.filter((s) => s.metricId !== null).map((s) => s.metricId)).toEqual(["A"]);
  });
});

describe("sectionOf / groupClaims", () => {
  it("maps claim ids to their memo section", () => {
    expect(sectionOf("headline")).toBe("headline");
    expect(sectionOf("leaks[0]")).toBe("leaks");
    expect(sectionOf("cash_outlook")).toBe("cash");
    expect(sectionOf("actions[1]")).toBe("actions");
    expect(sectionOf("going_well")).toBe("going_well");
  });

  it("groups claims in memo order", () => {
    const claim = (id: string): ClaimView => ({
      id,
      text: id,
      finding_ids: [],
      metric_ids: [],
      status: "verified",
      spans: [],
    });
    const sections = groupClaims([
      claim("actions[0]"),
      claim("headline"),
      claim("leaks[0]"),
      claim("cash_outlook"),
    ]);
    expect(sections.map((s) => s.key)).toEqual(["headline", "leaks", "cash", "actions"]);
  });
});
