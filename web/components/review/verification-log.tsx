"use client";

import { useCopy } from "@/lib/copy";

interface AttemptRow {
  index: number;
  figures_found: number;
  figures_verified: number;
  violations?: unknown[];
}

/**
 * The attempt-by-attempt verification report (docs/UI_SPEC.md section 5). Shows
 * the figures found and verified on each pass and how many violations remained —
 * all computed by the API's verifier.
 */
export function VerificationLog({ report }: { report: Record<string, unknown> }) {
  const { t } = useCopy();
  const attempts = (report.attempts as AttemptRow[] | undefined) ?? [];

  return (
    <div className="border-line bg-surface mt-2 overflow-x-auto rounded-md border p-3">
      <h3 className="text-ink text-sm font-medium">{t("ui.review.log_title")}</h3>
      <table className="mt-2 w-full text-left text-sm">
        <thead className="text-muted">
          <tr>
            <th className="py-1 pr-4 font-normal">#</th>
            <th className="py-1 pr-4 font-normal">{t("ui.review.metrics_columns.value")}</th>
            <th className="py-1 font-normal">!</th>
          </tr>
        </thead>
        <tbody className="text-ink">
          {attempts.map((attempt) => (
            <tr key={attempt.index} className="border-line border-t">
              <td className="py-1 pr-4">{t("ui.review.log_attempt", { n: attempt.index + 1 })}</td>
              <td className="py-1 pr-4">
                {attempt.figures_verified} / {attempt.figures_found}
              </td>
              <td className="py-1">{attempt.violations?.length ?? 0}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
