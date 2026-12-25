"use client";

import { useState } from "react";

import type { MemoView } from "@/lib/api";
import { deriveBadge, type BadgeTone } from "@/lib/badge";
import { useCopy } from "@/lib/copy";
import { VerificationLog } from "./verification-log";

const TONE_CLASS: Record<BadgeTone, string> = {
  verified: "border-verified/40 bg-verified-soft text-verified",
  edited: "border-teal/40 bg-teal-soft text-teal",
  caution: "border-caution/40 bg-caution-soft text-caution",
  neutral: "border-line bg-surface text-muted",
};

/**
 * Verification badge (docs/UI_SPEC.md section 5). It states the verification
 * fact the API computed — the web app decides nothing. Colour is never the only
 * signal: an icon and words always accompany it.
 */
export function VerificationBadge({
  memo,
  claimStatuses,
}: {
  memo: MemoView;
  claimStatuses: string[];
}) {
  const { t } = useCopy();
  const [showLog, setShowLog] = useState(false);
  const badge = deriveBadge(memo, claimStatuses);

  return (
    <div className="no-print">
      <div className={`flex items-center gap-2 rounded-md border px-3 py-2 text-sm ${TONE_CLASS[badge.tone]}`}>
        <span aria-hidden>{badge.icon}</span>
        <span>{t(`ui.badge.${badge.key}`, badge.vars)}</span>
      </div>
      <button
        type="button"
        onClick={() => setShowLog((open) => !open)}
        className="text-teal mt-2 text-xs underline"
      >
        {showLog ? t("ui.review.hide_log") : t("ui.review.show_log")}
      </button>
      {showLog && <VerificationLog report={memo.verification_report} />}
    </div>
  );
}
