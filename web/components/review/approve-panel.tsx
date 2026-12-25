"use client";

import { useState } from "react";

import { approveMemo } from "@/lib/api";
import { useCopy } from "@/lib/copy";

/**
 * Approve and release (docs/UI_SPEC.md section 5). Approval is enforced by the
 * API: this panel collects the accountant's name and confirmation and shows what
 * the API returns. Approve is blocked while any flagged figure is unresolved;
 * overridden figures (confirmed with a note at edit time) are released by
 * re-sending with `confirmed: true` when the API asks.
 */
export function ApprovePanel({
  workspaceId,
  token,
  hasUnresolved,
  editing = false,
  approvedBy,
  clientToken,
  onApproved,
}: {
  workspaceId: string;
  token: string | null;
  hasUnresolved: boolean;
  editing?: boolean;
  approvedBy: string | null;
  clientToken: string | null;
  onApproved: (name: string, clientToken: string) => void;
}) {
  const { t } = useCopy();
  const [name, setName] = useState(approvedBy ?? "");
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [needsConfirmation, setNeedsConfirmation] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [failed, setFailed] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [copied, setCopied] = useState(false);

  async function approve() {
    setBusy(true);
    setBlocked(false);
    setFailed(false);
    try {
      const result = await approveMemo(workspaceId, token, { approved_by: name.trim(), confirmed });
      if (!result.ok && result.reason === "confirmation_required") {
        setNeedsConfirmation(true);
        return;
      }
      if (result.ok) {
        onApproved(name.trim(), result.client_token);
      } else {
        setBlocked(true);
      }
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  if (clientToken) {
    const stamp = approvedBy ? t("approval_stamp", {
      name: approvedBy ?? name,
      date: new Date().toLocaleDateString(),
    }) : null;
    const link =
      typeof window !== "undefined"
        ? `${window.location.origin}/c/${workspaceId}#t=${clientToken}`
        : "";
    return (
      <section className="border-verified/40 bg-verified-soft no-print mt-6 rounded-lg border p-4">
        <h3 className="text-verified flex items-center gap-2 font-semibold">
          <span aria-hidden>✓</span>
          {t("ui.approve.approved_title")}
        </h3>
        <p className="text-ink mt-2 text-sm">{stamp}</p>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row">
          <input
            readOnly
            value={link}
            onFocus={(event) => event.currentTarget.select()}
            className="border-line bg-surface text-muted flex-1 rounded-md border px-3 py-2 text-sm"
          />
          <button
            type="button"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(link);
                setCopied(true);
                setTimeout(() => setCopied(false), 1500);
              } catch {
                /* clipboard may be blocked; the link is visible to copy by hand */
              }
            }}
            className="border-line hover:bg-paper rounded-md border px-3 py-2 text-sm"
          >
            {copied ? t("ui.setup.copied") : t("ui.approve.copy_client_link")}
          </button>
        </div>
        <p className="text-muted mt-2 text-xs">{t("ui.approve.client_link_note")}</p>
      </section>
    );
  }

  const canApprove = !busy && !editing && (!needsConfirmation || confirmed) && name.trim().length > 0 && reviewed && !hasUnresolved;

  return (
    <section className="border-line bg-surface no-print sticky bottom-0 mt-6 rounded-lg border p-4">
      <h3 className="text-ink font-semibold">{t("ui.approve.title")}</h3>
      <label className="mt-3 block text-sm">
        <span className="text-muted block">{t("ui.approve.name_label")}</span>
        <input
          type="text"
          value={name}
          placeholder={t("ui.approve.name_placeholder")}
          onChange={(event) => setName(event.currentTarget.value)}
          className="border-line mt-1 w-full rounded-md border px-3 py-2 text-sm"
        />
      </label>
      <label className="text-ink mt-3 flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={reviewed}
          onChange={(event) => setReviewed(event.currentTarget.checked)}
        />
        {t("ui.approve.review_checkbox")}
      </label>
      {editing && !hasUnresolved && <p role="status">{t("ui.approve.finish_edit")}</p>}
      {needsConfirmation && (
        <label className="mt-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={confirmed}
            onChange={(event) => setConfirmed(event.currentTarget.checked)} />
          {t("ui.approve.confirm_overrides")}
        </label>
      )}
      {failed && <p role="alert">{t("ui.setup.approval_error")}</p>}
      {(hasUnresolved || blocked) && (
        <p className="text-danger mt-2 text-sm">{t("ui.approve.blocked_violations")}</p>
      )}
      <button
        type="button"
        onClick={approve}
        disabled={!canApprove}
        className="bg-teal mt-3 w-full rounded-md px-4 py-2.5 text-sm font-medium text-on-accent disabled:cursor-not-allowed disabled:opacity-40"
      >
        {t("ui.approve.button")}
      </button>
    </section>
  );
}
