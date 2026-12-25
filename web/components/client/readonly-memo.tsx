"use client";

import type { ClaimView, MetricView } from "@/lib/api";
import { useCopy } from "@/lib/copy";
import { monthLabel } from "@/lib/date";
import { groupClaims, splitSpans, type SectionKey } from "@/lib/memo";
import { SourceChip } from "@/components/review/source-chip";

/**
 * The approved memo as the client sees it (docs/UI_SPEC.md section 6): read-only,
 * same template and chips as the Review page, with no edit controls. A thin
 * renderer — every figure is an API `display` string wrapped as a source chip
 * from the spans the API returned; nothing is formatted or verified here.
 */
export function ReadonlyMemo({
  business,
  lastMonth,
  claims,
  metrics,
}: {
  business: string;
  lastMonth: string | null;
  claims: ClaimView[];
  metrics: Record<string, MetricView>;
}) {
  const { t } = useCopy();
  const sections = groupClaims(claims);

  return (
    <article className="mx-auto max-w-[720px]">
      <h1 className="text-ink text-2xl font-semibold">{t("ui.review.title", { business })}</h1>
      {lastMonth && (
        <p className="text-muted mt-1 text-sm">
          {t("ui.review.period", { month: monthLabel(lastMonth) })}
        </p>
      )}

      {sections.map((section) => (
        <section key={section.key} className="mt-6">
          <h2 className="text-ink text-base font-semibold">
            {t(`section_titles.${section.key as SectionKey}`)}
          </h2>
          <div className="mt-2 space-y-3">
            {section.claims.map((claim) => (
              <p key={claim.id} className="text-ink leading-relaxed">
                {splitSpans(claim.text, claim.spans).map((segment, index) =>
                  segment.metricId ? (
                    <SourceChip key={index} text={segment.text} metric={metrics[segment.metricId]} />
                  ) : (
                    <span key={index}>{segment.text}</span>
                  ),
                )}
              </p>
            ))}
          </div>
        </section>
      ))}

      <p className="text-muted mt-8 text-xs">{t("projection_label")}</p>
    </article>
  );
}
