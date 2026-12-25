"use client";

import type { MetricView } from "@/lib/api";

/**
 * A source chip (docs/UI_SPEC.md section 5): every figure in the memo is a
 * traceable `<span class="fig">`. The CSS-only tooltip (web/app/globals.css)
 * opens on hover AND keyboard focus. The tooltip text is built from the metric's
 * API-provided label, period and key — the web app formats no figure here; it
 * shows the figure's own text and names where it came from.
 */
export function SourceChip({
  text,
  metric,
}: {
  text: string;
  metric: MetricView | undefined;
}) {
  const tip = metric
    ? [metric.label, metric.period_label, metric.key].filter(Boolean).join(", ")
    : undefined;
  return (
    <span className="fig" tabIndex={0} data-tip={tip}>
      {text}
    </span>
  );
}
