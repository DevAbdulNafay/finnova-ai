"use client";

import { useMemo, useState } from "react";

import { useCopy } from "@/lib/copy";
import { ValidationPanel, type ValidationReportShape } from "@/components/setup/validation-panel";
import type { ClaimState, MetricMap } from "./types";

export interface FindingRow {
  id: string;
  rule_key: string;
  severity: string;
  evidence?: string[];
  assumptions?: string[];
}

/**
 * The evidence panel (docs/UI_SPEC.md section 5): findings, assumptions, data
 * quality and the full metric catalog. Every value shown is an API `display`
 * string; this panel formats and decides nothing.
 */
export function EvidencePanel({
  findings,
  metrics,
  claims,
  validation,
}: {
  findings: FindingRow[];
  metrics: MetricMap;
  claims: ClaimState[];
  validation: ValidationReportShape;
}) {
  const { t } = useCopy();
  const [query, setQuery] = useState("");
  const [metricsOpen, setMetricsOpen] = useState(false);

  // Order findings as they appear in the memo (by claim order), then any extras.
  const ordered = useMemo(() => {
    const byId = new Map(findings.map((f) => [f.id, f]));
    const seen = new Set<string>();
    const out: FindingRow[] = [];
    for (const claim of claims) {
      for (const id of claim.findingIds) {
        const finding = byId.get(id);
        if (finding && !seen.has(id)) {
          seen.add(id);
          out.push(finding);
        }
      }
    }
    for (const finding of findings) {
      if (!seen.has(finding.id)) out.push(finding);
    }
    return out;
  }, [findings, claims]);

  const assumptions = useMemo(() => {
    const set = new Set<string>();
    for (const finding of findings) for (const a of finding.assumptions ?? []) set.add(a);
    return [...set];
  }, [findings]);

  const metricEntries = useMemo(() => {
    const q = query.trim().toLowerCase();
    return Object.entries(metrics).filter(([id, metric]) =>
      q
        ? `${id} ${metric.key} ${metric.label}`.toLowerCase().includes(q)
        : true,
    );
  }, [metrics, query]);

  return (
    <aside className="space-y-6">
      <h2 className="text-ink text-lg font-semibold">{t("ui.review.evidence_title")}</h2>

      {/* Findings */}
      <section>
        <h3 className="text-muted text-xs uppercase tracking-wide">{t("ui.review.findings_title")}</h3>
        <ul className="mt-2 space-y-3">
          {ordered.map((finding) => (
            <li key={finding.id} className="border-line bg-surface rounded-md border p-3">
              <div className="flex items-start justify-between gap-2">
                <span className="text-ink text-sm font-medium">
                  {t(`rule_labels.${finding.rule_key}`)}
                </span>
                <SeverityPill severity={finding.severity} />
              </div>
              {(finding.evidence ?? []).length > 0 && (
                <table className="mt-2 w-full text-left text-xs">
                  <tbody className="text-muted">
                    {(finding.evidence ?? []).map((metricId) => {
                      const metric = metrics[metricId];
                      if (!metric) return null;
                      return (
                        <tr key={metricId}>
                          <td className="py-0.5 pr-3">{metric.label}</td>
                          <td className="text-ink py-0.5 pr-3 font-medium">{metric.display ?? "—"}</td>
                          <td className="py-0.5">{metric.period_label}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </li>
          ))}
        </ul>
      </section>

      {/* What we assumed */}
      {assumptions.length > 0 && (
        <section>
          <h3 className="text-muted text-xs uppercase tracking-wide">{t("ui.review.assumptions_title")}</h3>
          <ul className="text-ink mt-2 list-disc space-y-1 pl-5 text-sm">
            {assumptions.map((a, index) => (
              <li key={index}>{a}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Data quality */}
      <section>
        <h3 className="text-muted text-xs uppercase tracking-wide">{t("ui.review.data_quality_title")}</h3>
        <div className="mt-2">
          {(validation.issues ?? []).some((issue) => issue.level === "warning") ? (
            <ValidationPanel report={validation} />
          ) : (
            <p className="text-muted text-sm">{t("ui.review.data_quality_empty")}</p>
          )}
        </div>
      </section>

      {/* Metrics */}
      <section>
        <button
          type="button"
          onClick={() => setMetricsOpen((open) => !open)}
          className="text-muted text-xs uppercase tracking-wide"
          aria-expanded={metricsOpen}
        >
          {t("ui.review.metrics_title")} {metricsOpen ? "▾" : "▸"}
        </button>
        {metricsOpen && (
          <div className="mt-2">
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.currentTarget.value)}
              placeholder={t("ui.review.metrics_search")}
              className="border-line bg-surface w-full rounded-md border px-2 py-1 text-sm"
            />
            <div className="mt-2 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-muted">
                  <tr>
                    <th className="py-1 pr-3 font-normal">{t("ui.review.metrics_columns.id")}</th>
                    <th className="py-1 pr-3 font-normal">{t("ui.review.metrics_columns.label")}</th>
                    <th className="py-1 pr-3 font-normal">{t("ui.review.metrics_columns.value")}</th>
                    <th className="py-1 font-normal">{t("ui.review.metrics_columns.period")}</th>
                  </tr>
                </thead>
                <tbody className="text-ink">
                  {metricEntries.map(([id, metric]) => (
                    <tr key={id} className="border-line border-t">
                      <td className="text-muted py-1 pr-3">{metric.key}</td>
                      <td className="py-1 pr-3">{metric.label}</td>
                      <td className="py-1 pr-3">{metric.display ?? "—"}</td>
                      <td className="py-1">{metric.period_label}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </aside>
  );
}

function SeverityPill({ severity }: { severity: string }) {
  const { t } = useCopy();
  const tone =
    severity === "high"
      ? "border-danger/40 bg-danger-soft text-danger"
      : severity === "medium"
        ? "border-caution/40 bg-caution-soft text-caution"
        : "border-line bg-surface text-muted";
  const icon = severity === "high" ? "▲" : severity === "medium" ? "●" : "○";
  return (
    <span className={`shrink-0 rounded border px-1.5 py-0.5 text-xs ${tone}`}>
      <span aria-hidden>{icon}</span> {t(`ui.review.severity.${severity}`)}
    </span>
  );
}
