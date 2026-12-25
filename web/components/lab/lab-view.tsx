"use client";

import { useEffect, useMemo, useState } from "react";

import {
  getMetricsCatalog,
  getWorkspace,
  injectFault,
  NotFoundError,
  recoverFault,
  type CatalogRow,
  type LabInjectResponse,
  type LabRecoverResponse,
  type Violation,
  type WorkspaceView,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useCopy } from "@/lib/copy";
import { resolveToken } from "@/lib/token";
import { AppShell, type WorkspaceSummary } from "@/components/app-shell";

type Phase = "loading" | "notfound" | "error" | "ready";

/**
 * The Verifier lab (docs/UI_SPEC.md section 7): inject one of the eight faults,
 * see the verifier reject it (labelled as injected by us, not the model), then
 * run the real recovery and browse the metric catalog. Nothing is saved; the
 * stored memo is untouched.
 */
export function LabView({ id }: { id: string }) {
  const { t, raw } = useCopy();
  const { user, loading: authLoading, isConfigured } = useAuth();
  const [token, setToken] = useState<string | null>(null);
  const [view, setView] = useState<WorkspaceView | null>(null);
  const [catalog, setCatalog] = useState<CatalogRow[]>([]);
  const [phase, setPhase] = useState<Phase>("loading");

  const [fault, setFault] = useState("");
  const [injected, setInjected] = useState<LabInjectResponse | null>(null);
  const [recovered, setRecovered] = useState<LabRecoverResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [search, setSearch] = useState("");

  const faultLabels = (raw("ui.lab.faults") as Record<string, string> | undefined) ?? {};

  useEffect(() => {
    let active = true;
    const resolved = resolveToken(id);
    Promise.all([getWorkspace(id, resolved), getMetricsCatalog()])
      .then(([workspace, rows]) => {
        if (!active) return;
        setToken(resolved);
        setView(workspace);
        setCatalog(rows);
        const first = Object.keys(faultLabels)[0] ?? "digit_swap";
        setFault(first);
        setPhase("ready");
      })
      .catch((error) => {
        if (active) setPhase(error instanceof NotFoundError ? "notfound" : "error");
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    if (isConfigured && !authLoading && !user) {
      let cancelled = false;
      void Promise.resolve().then(() => {
        if (cancelled) return;
        setToken(null);
        setView(null);
        setInjected(null);
        setRecovered(null);
        setPhase("notfound");
      });
      return () => {
        cancelled = true;
      };
    }
  }, [isConfigured, authLoading, user]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return catalog;
    return catalog.filter((row) =>
      [row.id, row.key, row.family, row.unit].some((v) => v.toLowerCase().includes(q)),
    );
  }, [catalog, search]);

  async function onInject() {
    if (!fault || busy) return;
    setBusy(true);
    setRecovered(null);
    try {
      setInjected(await injectFault(id, token, fault));
    } catch {
      setInjected(null);
    } finally {
      setBusy(false);
    }
  }

  async function onRecover() {
    if (!fault || busy) return;
    setBusy(true);
    try {
      setRecovered(await recoverFault(id, token, fault));
    } catch {
      setRecovered(null);
    } finally {
      setBusy(false);
    }
  }

  if (phase === "loading") return <p className="text-muted p-8 text-sm">{t("ui.loading")}</p>;
  if (phase === "notfound") return <p className="text-ink p-8">{t("ui.not_found")}</p>;
  if (phase === "error" || !view) return <p className="text-danger p-8">{t("error_generic")}</p>;

  const name = typeof view.context.name === "string" ? view.context.name : "";
  const summary: WorkspaceSummary = {
    id,
    name,
    hasMemo: view.memo !== null,
    approved: view.status === "approved",
    token,
  };

  const recoveryKey =
    recovered?.recovery === "retry_succeeded"
      ? "ui.lab.recovery_retry"
      : recovered?.recovery === "dropped"
        ? "ui.lab.recovery_dropped"
        : "ui.lab.recovery_clean";

  return (
    <AppShell workspace={summary}>
      <div className="mx-auto max-w-4xl px-6 py-8">
        <h1 className="text-ink text-2xl font-semibold">{t("ui.lab.title")}</h1>
        <p className="text-muted mt-1 text-sm">{t("ui.lab.intro")}</p>

        <div className="mt-6 flex flex-wrap items-end gap-3">
          <label className="text-sm">
            <span className="text-muted block">{t("ui.lab.fault_label")}</span>
            <select
              value={fault}
              onChange={(e) => {
                setFault(e.target.value);
                setInjected(null);
                setRecovered(null);
              }}
              className="border-line mt-1 rounded-md border p-2 text-sm"
            >
              {Object.entries(faultLabels).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            onClick={onInject}
            disabled={busy}
            className="bg-ink text-paper rounded-md px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {busy && !injected ? t("ui.lab.injecting") : t("ui.lab.inject")}
          </button>
        </div>

        {injected && (() => {
          const violations = injected.violations as unknown as Violation[];
          return (
          <div className="mt-6">
            <div className="bg-caution-soft text-caution rounded-md p-3 text-sm" role="status">
              {t("fault_banner")}
            </div>

            <div className="border-danger/40 bg-danger-soft mt-4 rounded-md border p-4">
              <h2 className="text-ink text-base font-semibold">{t("ui.lab.rejected_title")}</h2>
              <p className="text-muted mt-1 text-xs">{injected.description}</p>
              <p className="text-ink mt-3">
                <span className="text-muted text-xs uppercase tracking-wide">
                  {t("ui.lab.corrupted_label")}
                </span>
                <br />
                {highlight(injected.corrupted.text, violations)}
              </p>
              <ul className="mt-3 space-y-1">
                {violations.map((v, i) => (
                  <li key={i} className="text-danger text-sm">
                    <span className="font-mono text-xs">{v.code}</span> — “{v.token}”
                  </li>
                ))}
              </ul>
            </div>

            <button
              type="button"
              onClick={onRecover}
              disabled={busy}
              className="bg-teal mt-4 rounded-md px-4 py-2 text-sm font-medium text-on-accent disabled:opacity-50"
            >
              {busy && !recovered ? t("ui.lab.recovering") : t("ui.lab.run_recovery")}
            </button>
          </div>
          );
        })()}

        {recovered && (
          <div className="border-verified/40 bg-verified-soft mt-4 rounded-md border p-4">
            <h2 className="text-ink text-base font-semibold">{t("ui.lab.recovery_title")}</h2>
            <p className="text-ink mt-1 text-sm">{t(recoveryKey)}</p>
            <dl className="text-muted mt-3 grid grid-cols-3 gap-2 text-sm">
              <div>
                <dt className="text-xs uppercase tracking-wide">{t("ui.lab.figures_before")}</dt>
                <dd className="text-ink font-semibold">{recovered.figures_before}</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wide">{t("ui.lab.figures_after")}</dt>
                <dd className="text-ink font-semibold">{recovered.figures_after}</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wide">{t("ui.lab.retries")}</dt>
                <dd className="text-ink font-semibold">{recovered.attempts}</dd>
              </div>
            </dl>
            <p className="text-ink mt-3">
              <span className="text-muted text-xs uppercase tracking-wide">
                {t("ui.lab.final_claim_label")}
              </span>
              <br />
              {recovered.final_claim.text}
            </p>
          </div>
        )}

        <section className="mt-10">
          <h2 className="text-ink text-base font-semibold">{t("ui.lab.catalog_title")}</h2>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("ui.lab.catalog_search")}
            className="border-line mt-2 w-full rounded-md border p-2 text-sm md:w-72"
          />
          <div className="mt-3 max-h-96 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-muted sticky top-0 bg-paper text-xs uppercase tracking-wide">
                <tr>
                  <th className="py-1 pr-3">{t("ui.lab.catalog_columns.id")}</th>
                  <th className="py-1 pr-3">{t("ui.lab.catalog_columns.key")}</th>
                  <th className="py-1 pr-3">{t("ui.lab.catalog_columns.family")}</th>
                  <th className="py-1">{t("ui.lab.catalog_columns.unit")}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => (
                  <tr key={row.id} className="border-line border-t">
                    <td className="py-1 pr-3 font-mono text-xs">{row.id}</td>
                    <td className="py-1 pr-3 font-mono text-xs">{row.key}</td>
                    <td className="text-muted py-1 pr-3">{row.family}</td>
                    <td className="text-muted py-1">{row.unit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </AppShell>
  );
}

/** Highlight the first violation's token in the corrupted text (demo clarity). */
function highlight(text: string, violations: Violation[]) {
  const token = violations[0]?.token;
  if (!token) return text;
  const index = text.indexOf(token);
  if (index < 0) return text;
  return (
    <>
      {text.slice(0, index)}
      <mark className="bg-danger/20 text-danger rounded px-1">{token}</mark>
      {text.slice(index + token.length)}
    </>
  );
}
