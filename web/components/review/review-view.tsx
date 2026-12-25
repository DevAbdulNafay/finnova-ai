"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowLeft, Download, Plus, Printer, Share2 } from "lucide-react";

import {
  getWorkspace,
  NotFoundError,
  type SpanView,
  type Violation,
  type WorkspaceView,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useCopy } from "@/lib/copy";
import { monthLabel } from "@/lib/date";
import { clearClientToken, getClientToken, getToken, resolveToken, storeClientToken } from "@/lib/token";
import { AppShell, type WorkspaceSummary } from "@/components/app-shell";
import type { ValidationReportShape } from "@/components/setup/validation-panel";
import { ApprovePanel } from "./approve-panel";
import { BarCard, LineCard, TileCard, ValueCard, type SeriesPoint } from "./dashboard/kpi-card";
import { FindingsPanel, type PanelFinding } from "./dashboard/findings-panel";
import { EvidencePanel, type FindingRow } from "./evidence-panel";
import { Memo } from "./memo";
import { VerificationBadge } from "./verification-badge";
import type { ClaimState, ViolationMap } from "./types";

type Phase = "loading" | "notfound" | "error" | "ready";

interface MonthRow {
  month: string;
  revenue: number | null;
  cash: number | null;
}

const SHORT_MONTH = (month: string) => monthLabel(month).slice(0, 3);

/**
 * The Review page, laid out as the FINNOVA-exact overview dashboard.
 * Syncs workspace metadata with Firebase Firestore user records when signed in.
 */
export function ReviewView({ id }: { id: string }) {
  const { t, loaded } = useCopy();
  const {
    user,
    loading: authLoading,
    recordsLoading,
    isConfigured,
    records,
    markDocumentApproved,
    clearDocumentApproval,
    saveDocumentRecord,
  } = useAuth();
  const [token, setToken] = useState<string | null>(null);
  const [view, setView] = useState<WorkspaceView | null>(null);
  const [phase, setPhase] = useState<Phase>("loading");

  const [claims, setClaims] = useState<ClaimState[]>([]);
  const [violations, setViolations] = useState<ViolationMap>({});
  const [editing, setEditing] = useState(false);
  const [editVersion, setEditVersion] = useState(0);
  const [approved, setApproved] = useState(false);
  const [approvedBy, setApprovedBy] = useState<string | null>(null);
  const [clientToken, setClientToken] = useState<string | null>(null);
  const [copiedShare, setCopiedShare] = useState(false);

  useEffect(() => {
    let active = true;
    const resolved = resolveToken(id);
    getWorkspace(id, resolved)
      .then((workspace) => {
        if (!active || (resolved && getToken(id) !== resolved)) return;
        setToken(resolved);
        setView(workspace);
        setApproved(workspace.status === "approved");
        if (workspace.status === "approved") {
          setClientToken(getClientToken(id));
        } else {
          clearClientToken(id);
          setClientToken(null);
        }
        if (workspace.memo) {
          setClaims(
            workspace.memo.claims.map((claim) => ({
              id: claim.id,
              text: claim.text,
              spans: claim.spans,
              status: claim.status,
              findingIds: claim.finding_ids,
              metricIds: claim.metric_ids,
            })),
          );
        }
        setPhase("ready");
      })
      .catch((error) => {
        if (active) setPhase(error instanceof NotFoundError ? "notfound" : "error");
      });
    return () => {
      active = false;
    };
  }, [id]);

  // Clear loaded workspace immediately if the user signs out while viewing it
  useEffect(() => {
    if (isConfigured && !authLoading && !user && !getToken(id)) {
      let cancelled = false;
      void Promise.resolve().then(() => {
        if (cancelled) return;
        setToken(null);
        setView(null);
        setClaims([]);
        setViolations({});
        setApproved(false);
        setApprovedBy(null);
        setClientToken(null);
        setPhase("notfound");
      });
      return () => {
        cancelled = true;
      };
    }
  }, [isConfigured, authLoading, user, id]);

  // Keep user's saved record up to date when workspace loads (only after auth resolves)
  useEffect(() => {
    if (!view || phase !== "ready") return;
    if (authLoading || recordsLoading || !token) return;
    const businessName =
      typeof view.context.name === "string" && view.context.name ? view.context.name : "Workspace";
    const rows = view.chart_series as unknown as MonthRow[];
    const lastMonth = rows.length > 0 ? (rows[rows.length - 1].month ?? null) : null;
    const metrics = Object.values(view.metrics).filter((m) => m.display);
    const findings = view.findings as unknown as PanelFinding[];
    const now = new Date().toISOString();

    const existing = records.find((r) => r.workspaceId === id);
    const resolvedClientToken =
      clientToken ?? existing?.clientToken ?? getClientToken(id) ?? null;
    if (view.status === "approved" && resolvedClientToken && !clientToken) {
      void Promise.resolve().then(() => setClientToken(resolvedClientToken));
    }

    void saveDocumentRecord({
      workspaceId: id,
      businessName,
      periodLabel: lastMonth ? monthLabel(lastMonth) : "Current period",
      status: view.status === "approved" ? "approved" : "draft",
      accountantToken: token ?? existing?.accountantToken ?? null,
      clientToken: view.status === "approved" ? resolvedClientToken : null,
      findingsCount: findings.length,
      highFindingsCount: findings.filter((f) => f.severity === "high").length,
      headlineMetricLabel: metrics[0]?.label ?? "Headline",
      headlineMetricValue: metrics[0]?.display ?? "—",
      source: existing?.source ?? "upload",
      createdAt: existing?.createdAt ?? now,
      updatedAt: now,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, id, authLoading, recordsLoading, user]);

  function onClaimSaved(claimId: string, next: { text: string; spans: SpanView[]; status: string }) {
    setEditVersion((version) => version + 1);
    setClaims((prev) => prev.map((claim) => (claim.id === claimId ? { ...claim, ...next } : claim)));
    setApproved(false);
    clearClientToken(id);
    setClientToken(null);
    void clearDocumentApproval(id);
  }

  function onClaimViolations(claimId: string, next: Violation[]) {
    setViolations((prev) => ({ ...prev, [claimId]: next }));
  }

  function exportJson() {
    if (!view) return;
    const current = {
      ...view,
      status: approved ? "approved" : "generated",
      memo: view.memo && {
        ...view.memo,
        claims: view.memo.claims.map((claim) => {
          const edited = claims.find((c) => c.id === claim.id);
          return edited ? { ...claim, text: edited.text, status: edited.status, spans: edited.spans } : claim;
        }),
      },
    };
    const blob = new Blob([JSON.stringify(current, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(typeof view.context.name === "string" ? view.context.name : "memo").replace(/\s+/g, "-").toLowerCase()}-report.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (!loaded || phase === "loading") {
    return <p className="text-muted p-8 text-sm">{t("ui.loading")}</p>;
  }
  if (phase === "notfound") {
    return <p className="text-ink p-8">{t("ui.not_found")}</p>;
  }
  if (phase === "error" || !view) {
    return <p className="text-danger p-8">{t("error_generic")}</p>;
  }

  const name = typeof view.context.name === "string" ? view.context.name : "";
  const summary: WorkspaceSummary = { id, name, hasMemo: view.memo !== null, approved, token };

  if (!view.memo) {
    return (
      <AppShell workspace={summary}>
        <p className="text-muted p-8">{t("ui.review.data_quality_empty")}</p>
      </AppShell>
    );
  }

  const rows = view.chart_series as unknown as MonthRow[];
  const lastMonth = rows.length > 0 ? (rows[rows.length - 1].month ?? null) : null;
  const hasUnresolved = Object.values(violations).some((list) => list.length > 0);
  const claimStatuses = claims.map((claim) => claim.status);
  const findings = view.findings as unknown as PanelFinding[];

  const metrics = Object.values(view.metrics).filter((metric) => metric.display);
  const [first, second, third, fourth] = metrics;
  const revenueSeries: SeriesPoint[] = rows.map((row) => ({
    label: SHORT_MONTH(row.month),
    value: row.revenue,
  }));
  const cashSeries: SeriesPoint[] = rows.map((row) => ({ label: row.month, value: row.cash }));

  return (
    <AppShell workspace={summary}>
      <div className="mx-auto max-w-[1280px] space-y-6 px-4 pt-5 pb-12">
        {/* FINNOVA Title & Action Row */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <Link
              href="/documents"
              aria-label="Back to documents"
              className="bg-surface border-line text-ink hover:border-accent flex h-10 w-10 items-center justify-center rounded-full border shadow-2xs transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <div>
              <h1 className="text-ink text-2xl font-bold tracking-tight sm:text-3xl">
                {t("ui.dashboard.overview")}
              </h1>
              <p className="text-muted mt-0.5 text-sm">
                {name}
                {lastMonth ? ` · ${t("ui.review.period", { month: monthLabel(lastMonth) })}` : ""}
              </p>
            </div>
          </div>

          <div className="no-print flex flex-wrap items-center gap-2.5">
            <VerificationBadge memo={view.memo} claimStatuses={claimStatuses} />

            <button
              type="button"
              onClick={exportJson}
              title="Export verified JSON report"
              className="bg-surface border-line text-ink hover:border-accent flex h-10 items-center gap-1.5 rounded-full border px-3.5 text-xs font-medium shadow-2xs transition-colors"
            >
              <Download className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Export</span>
            </button>

            <button
              type="button"
              onClick={() => window.print()}
              title="Print or save PDF"
              className="bg-surface border-line text-ink hover:border-accent flex h-10 items-center gap-1.5 rounded-full border px-3.5 text-xs font-medium shadow-2xs transition-colors"
            >
              <Printer className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">PDF</span>
            </button>

            {approved && clientToken && (
              <button
                type="button"
                onClick={() => {
                  const url = `${window.location.origin}/c/${id}#t=${clientToken}`;
                  void navigator.clipboard?.writeText(url);
                  setCopiedShare(true);
                  setTimeout(() => setCopiedShare(false), 1800);
                }}
                className="bg-verified-soft text-verified flex h-10 items-center gap-1.5 rounded-full px-3.5 text-xs font-semibold"
              >
                <Share2 className="h-3.5 w-3.5" />
                {copiedShare ? "Copied link" : "Share client"}
              </button>
            )}

            <Link
              href="/"
              className="bg-accent text-on-accent hover:bg-accent/90 flex h-10 items-center gap-1.5 rounded-full px-5 text-xs font-semibold shadow-sm transition-colors sm:text-sm"
            >
              <Plus className="h-4 w-4" />
              {t("ui.dashboard.new_memo_cta")}
            </Link>
          </div>
        </div>

        {/* 4-Column FINNOVA KPI Row */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {first && (
            <ValueCard
              metric={first}
              findingsCount={findings.length}
              highCount={findings.filter((f) => f.severity === "high").length}
            />
          )}
          {second && rows.length > 0 && <BarCard metric={second} series={revenueSeries} />}
          {third && rows.length > 0 && <LineCard metric={third} series={cashSeries} />}
          {fourth && (
            <TileCard
              metric={fourth}
              tiles={metrics.filter((m) => m !== fourth).slice(0, 3)}
              approved={approved}
              onAction={() =>
                document.getElementById("approve")?.scrollIntoView({ behavior: "smooth" })
              }
            />
          )}
        </div>

        {/* FINNOVA Dark Master-Detail Findings Panel */}
        <FindingsPanel
          findings={findings}
          metrics={view.metrics}
          businessName={name}
          workspaceId={id}
          token={token}
          onApprove={() =>
            document.getElementById("approve")?.scrollIntoView({ behavior: "smooth" })
          }
        />

        {/* Memo, Approval and Evidence */}
        <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
          <div className="space-y-6">
            <section className="bg-surface border-line rounded-3xl border p-6 shadow-sm">
              <h2 className="text-ink mb-4 text-lg font-semibold">{t("ui.dashboard.memo")}</h2>
              <Memo
                business={name}
                lastMonth={lastMonth}
                claims={claims}
                metrics={view.metrics}
                violations={violations}
                workspaceId={id}
                token={token}
                onEditing={setEditing}
                onClaimSaved={onClaimSaved}
                onClaimViolations={onClaimViolations}
              />
            </section>
            <div id="approve">
              <ApprovePanel
                workspaceId={id}
                token={token}
                key={editVersion}
                editing={editing}
                hasUnresolved={hasUnresolved}
                approvedBy={approvedBy}
                clientToken={clientToken}
                onApproved={(approver, issued) => {
                  setApprovedBy(approver);
                  setClientToken(issued);
                  setApproved(true);
                  storeClientToken(id, issued);
                  void markDocumentApproved(id, issued, {
                    businessName: name || "Workspace",
                    periodLabel: lastMonth ? monthLabel(lastMonth) : "Current period",
                    accountantToken: token,
                    findingsCount: findings.length,
                    highFindingsCount: findings.filter((f) => f.severity === "high").length,
                    headlineMetricLabel: first?.label ?? "Headline",
                    headlineMetricValue: first?.display ?? "—",
                  });
                }}
              />
            </div>
          </div>
          <section className="bg-surface border-line rounded-3xl border p-6 shadow-sm">
            <h2 className="text-ink mb-4 text-lg font-semibold">{t("ui.dashboard.evidence")}</h2>
            <EvidencePanel
              findings={view.findings as unknown as FindingRow[]}
              metrics={view.metrics}
              claims={claims}
              validation={view.validation as unknown as ValidationReportShape}
            />
          </section>
        </div>
      </div>
    </AppShell>
  );
}
