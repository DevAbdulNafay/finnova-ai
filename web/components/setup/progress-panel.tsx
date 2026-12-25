"use client";

import { useCopy } from "@/lib/copy";

export type GenStep = "reading" | "computing" | "finding" | "writing" | "verifying";

export const GEN_STEPS: GenStep[] = ["reading", "computing", "finding", "writing", "verifying"];

/**
 * Progress for the generation stream (docs/UI_SPEC.md section 4). Each step ticks
 * as the API reports it; the verify step shows "attempt m of 3" during retries.
 */
export function ProgressPanel({
  current,
  attempts,
  totalAttempts,
}: {
  current: GenStep | "done" | null;
  attempts: number;
  totalAttempts: number;
}) {
  const { t } = useCopy();
  const activeIndex = current === "done" ? GEN_STEPS.length : current ? GEN_STEPS.indexOf(current) : -1;

  return (
    <ol className="space-y-2" aria-label={t("ui.setup.generating")}>
      {GEN_STEPS.map((step, index) => {
        const state = index < activeIndex ? "done" : index === activeIndex ? "current" : "todo";
        const mark = state === "done" ? "✓" : state === "current" ? "●" : "○";
        const color =
          state === "done" ? "text-verified" : state === "current" ? "text-teal" : "text-muted";
        const showAttempt = step === "verifying" && state !== "todo" && attempts > 1;
        return (
          <li key={step} className="flex items-center gap-2 text-sm">
            <span aria-hidden className={`${color} w-4 text-center`}>
              {mark}
            </span>
            <span className={state === "todo" ? "text-muted" : "text-ink"}>
              {t(`ui.setup.steps.${step}`)}
              {showAttempt && (
                <span className="text-muted ml-2 text-xs">
                  {t("ui.setup.attempt", { n: attempts, total: totalAttempts })}
                </span>
              )}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
