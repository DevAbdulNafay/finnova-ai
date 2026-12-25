"use client";

import { useState } from "react";

import { useCopy } from "@/lib/copy";

export interface ValidationIssue {
  code: string;
  level: "error" | "warning";
  message: string;
  sheet?: string | null;
  row?: number | null;
  column?: number | null;
}

export interface ValidationReportShape {
  issues?: ValidationIssue[];
}

/**
 * Shows ingest validation results (docs/UI_SPEC.md section 4). Errors are red and
 * block generation; warnings are amber and dismissible. Messages already name the
 * table, row and column, so this component only displays them — it decides nothing
 * about the numbers.
 */
export function ValidationPanel({ report }: { report: ValidationReportShape }) {
  const { t } = useCopy();
  const [dismissed, setDismissed] = useState<Set<number>>(new Set());

  const issues = report.issues ?? [];
  const errors = issues.filter((issue) => issue.level === "error");
  const warnings = issues
    .map((issue, index) => ({ issue, index }))
    .filter(({ issue }) => issue.level === "warning");

  if (errors.length === 0 && warnings.length === 0) return null;

  return (
    <div className="space-y-4">
      {errors.length > 0 && (
        <section
          className="border-danger/40 bg-danger-soft rounded-md border p-4"
          aria-label={t("ui.setup.errors_title")}
        >
          <h3 className="text-danger flex items-center gap-2 text-sm font-semibold">
            <span aria-hidden>✕</span>
            {t("ui.setup.errors_title")}
          </h3>
          <ul className="text-ink mt-2 list-disc space-y-1 pl-5 text-sm">
            {errors.map((issue, index) => (
              <li key={`${issue.code}-${index}`}>{issue.message}</li>
            ))}
          </ul>
        </section>
      )}

      {warnings.some(({ index }) => !dismissed.has(index)) && (
        <section
          className="border-caution/40 bg-caution-soft rounded-md border p-4"
          aria-label={t("ui.setup.warnings_title")}
        >
          <h3 className="text-caution flex items-center gap-2 text-sm font-semibold">
            <span aria-hidden>!</span>
            {t("ui.setup.warnings_title")}
          </h3>
          <ul className="text-ink mt-2 space-y-1 text-sm">
            {warnings
              .filter(({ index }) => !dismissed.has(index))
              .map(({ issue, index }) => (
                <li key={`${issue.code}-${index}`} className="flex items-start justify-between gap-3">
                  <span>{issue.message}</span>
                  <button
                    type="button"
                    className="text-muted hover:text-ink shrink-0 text-xs underline"
                    onClick={() => setDismissed((prev) => new Set(prev).add(index))}
                  >
                    {t("ui.setup.dismiss")}
                  </button>
                </li>
              ))}
          </ul>
        </section>
      )}
    </div>
  );
}
