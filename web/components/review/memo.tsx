"use client";

import { useState } from "react";

import type { SpanView, Violation } from "@/lib/api";
import { useCopy } from "@/lib/copy";
import { monthLabel } from "@/lib/date";
import { groupClaims, splitSpans, type SectionKey } from "@/lib/memo";
import { ClaimEditor } from "./claim-editor";
import { SourceChip } from "./source-chip";
import type { ClaimState, MetricMap, ViolationMap } from "./types";

/**
 * The memo (docs/UI_SPEC.md section 5). A thin renderer: it draws the claims,
 * spans and figures the API returned. Figures become source chips; nothing is
 * formatted or verified here. Editing a claim is delegated to the API via
 * <ClaimEditor>; this component only shows what comes back.
 */
export function Memo({
  business,
  lastMonth,
  claims,
  metrics,
  violations,
  workspaceId,
  token,
  onEditing,
  onClaimSaved,
  onClaimViolations,
}: {
  business: string;
  lastMonth: string | null;
  claims: ClaimState[];
  metrics: MetricMap;
  violations: ViolationMap;
  workspaceId: string;
  token: string | null;
  onEditing: (active: boolean) => void;
  onClaimSaved: (claimId: string, next: { text: string; spans: SpanView[]; status: string }) => void;
  onClaimViolations: (claimId: string, violations: Violation[]) => void;
}) {
  const { t } = useCopy();
  const [editing, setEditing] = useState<string | null>(null);
  const sections = groupClaims(claims);

  return (
    <article className="mx-auto max-w-[720px]">
      <h1 className="text-ink text-2xl font-semibold">
        {t("ui.review.title", { business })}
      </h1>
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
            {section.claims.map((claim) => {
              const hasViolation = (violations[claim.id]?.length ?? 0) > 0;
              return (
                <div key={claim.id} className="group">
                  <p
                    className={`text-ink leading-relaxed ${
                      hasViolation ? "border-danger border-l-2 pl-3" : ""
                    }`}
                  >
                    {splitSpans(claim.text, claim.spans).map((segment, index) =>
                      segment.metricId ? (
                        <SourceChip
                          key={index}
                          text={segment.text}
                          metric={metrics[segment.metricId]}
                        />
                      ) : (
                        <span key={index}>{segment.text}</span>
                      ),
                    )}{" "}
                    <button
                      type="button"
                      onClick={() => {
                        if (editing) onClaimViolations(editing, []);
                        onEditing(editing !== claim.id);
                        setEditing(editing === claim.id ? null : claim.id);
                      }}
                      className="no-print text-teal align-baseline text-xs underline opacity-60 hover:opacity-100"
                    >
                      {t("ui.review.edit")}
                    </button>
                  </p>
                  {editing === claim.id && (
                    <ClaimEditor
                      claim={claim}
                      workspaceId={workspaceId}
                      token={token}
                      onSaved={(next) => {
                        onEditing(false);
                          onClaimSaved(claim.id, next);
                        setEditing(null);
                      }}
                      onViolations={onClaimViolations}
                      onCancel={() => {
                          onClaimViolations(claim.id, []);
                          onEditing(false);
                          setEditing(null);
                        }}
                    />
                  )}
                </div>
              );
            })}
          </div>
        </section>
      ))}

      <p className="text-muted mt-8 text-xs">{t("projection_label")}</p>
    </article>
  );
}
