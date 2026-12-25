"use client";

import { useRef, useState } from "react";

import { editClaim, verifyClaim, type SpanView, type Violation } from "@/lib/api";
import { useCopy } from "@/lib/copy";
import type { ClaimState } from "./types";

/**
 * Edit one claim (docs/UI_SPEC.md section 5). The web app never decides whether a
 * number is valid: it sends the text to the API and renders the result. A clean
 * edit (PUT 200) is saved; a violating edit (PUT 422) is shown inline, and the
 * accountant may confirm it as an override with a required note, which the API
 * records. Verify-on-blur gives live feedback before saving; PUT is the commit.
 */
export function ClaimEditor({
  claim,
  workspaceId,
  token,
  onSaved,
  onViolations,
  onCancel,
}: {
  claim: ClaimState;
  workspaceId: string;
  token: string | null;
  onSaved: (next: { text: string; spans: SpanView[]; status: string }) => void;
  onViolations: (claimId: string, violations: Violation[]) => void;
  onCancel: () => void;
}) {
  const { t } = useCopy();
  const [text, setText] = useState(claim.text);
  const [violations, setViolations] = useState<Violation[]>([]);
  const [overriding, setOverriding] = useState(false);
  const [note, setNote] = useState("");
  const revision = useRef(0);
  const [failed, setFailed] = useState(false);
  const [saving, setSaving] = useState(false);

  async function onBlur() {
    if (text.trim() === claim.text.trim()) return;
    try {
      const version = revision.current;
      const result = await verifyClaim(workspaceId, claim.id, token, text);
      if (version !== revision.current) return;
      const errors = result.ok ? [] : result.violations;
      setViolations(errors);
      onViolations(claim.id, errors);
    } catch {
      /* a network blip here only affects the live preview; Save re-checks */
    }
  }

  async function save() {
    revision.current++;
    setFailed(false);
    setSaving(true);
    try {
      const result = await editClaim(workspaceId, claim.id, token, {
        text,
        override_note: overriding && note.trim() ? note.trim() : undefined,
      });
      if (result.ok) {
        onViolations(claim.id, []);
        onSaved({ text: result.text, spans: result.spans, status: result.status });
      } else {
        setViolations(result.violations);
        onViolations(claim.id, result.violations);
        setOverriding(false);
      }
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  }

  const canSave =
    !saving && text.trim().length > 0 && (violations.length === 0 || (overriding && note.trim().length > 0));

  return (
    <div className="border-line bg-paper mt-2 rounded-md border p-3">
      {failed && <p role="alert">{t("ui.approve.edit_failed")}</p>}
      <textarea
        value={text}
        disabled={saving}
        onChange={(event) => {
          revision.current++;
          setText(event.currentTarget.value);
          setViolations([]);
          setOverriding(false);
          setNote("");
        }}
        onBlur={onBlur}
        rows={3}
        className="border-line bg-surface text-ink w-full rounded-md border px-3 py-2 text-sm"
        aria-label={t("ui.review.edit")}
      />

      {violations.length > 0 && (
        <ul className="text-danger mt-2 space-y-1 text-sm" role="alert">
          {violations.map((violation, index) => (
            <li key={`${violation.code}-${index}`}>
              <span aria-hidden>✕</span>{" "}
              {t(`ui.review.violations.${violation.code}`, { token: violation.token })}
            </li>
          ))}
        </ul>
      )}

      {violations.length > 0 && (
        <div className="border-caution/40 bg-caution-soft mt-2 rounded-md border p-2">
          <label className="text-caution flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={overriding}
              onChange={(event) => setOverriding(event.currentTarget.checked)}
            />
            {t("ui.approve.override_prompt")}
          </label>
          {overriding && (
            <label className="mt-2 block text-sm">
              <span className="text-muted block">{t("ui.approve.override_note_label")}</span>
              <input
                type="text"
                value={note}
                onChange={(event) => setNote(event.currentTarget.value)}
                className="border-line bg-surface mt-1 w-full rounded-md border px-2 py-1 text-sm"
              />
            </label>
          )}
        </div>
      )}

      <div className="mt-3 flex gap-2">
        <button
          type="button"
          onClick={save}
          disabled={!canSave}
          className="bg-teal rounded-md px-3 py-1.5 text-sm font-medium text-on-accent disabled:opacity-40"
        >
          {saving ? t("ui.review.saving") : t("ui.review.save")}
        </button>
        <button
          type="button"
          disabled={saving}
          onClick={onCancel}
          className="border-line hover:bg-surface rounded-md border px-3 py-1.5 text-sm"
        >
          {t("ui.review.cancel")}
        </button>
      </div>
    </div>
  );
}
