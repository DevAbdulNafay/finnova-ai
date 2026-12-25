"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowUpRight, MessageSquare, Sparkles } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { getWorkspace, type WorkspaceView } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useCopy } from "@/lib/copy";
import { getClientToken } from "@/lib/token";

interface FindingItem {
  id: string;
  rule_key: string;
  severity: string;
  evidence?: string[];
  assumptions?: string[];
}

function formatCategory(ruleKey: string): string {
  return ruleKey
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function severityDot(severity: string): string {
  if (severity === "high") return "bg-[#b43c3c]";
  if (severity === "medium") return "bg-[#9a5226]";
  return "bg-[#245c3e]";
}

function severityPill(severity: string): string {
  if (severity === "high") return "bg-[#fbeaea] text-[#b43c3c]";
  if (severity === "medium") return "bg-[#f8e8df] text-[#9a5226]";
  return "bg-[#e5efe7] text-[#245c3e]";
}

export function InsightsView() {
  const { raw } = useCopy();
  const { records } = useAuth();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [severity, setSeverity] = useState<"all" | "high" | "medium" | "info">("all");
  const [ws, setWs] = useState<WorkspaceView | null>(null);

  const activeRecord = useMemo(
    () => records.find((r) => r.workspaceId === selectedId) ?? records[0] ?? null,
    [records, selectedId],
  );

  useEffect(() => {
    if (!activeRecord) {
      void Promise.resolve().then(() => {
        setWs(null);
        setSelectedId(null);
      });
      return;
    }
    let cancelled = false;
    getWorkspace(activeRecord.workspaceId, activeRecord.accountantToken)
      .then((data) => {
        if (!cancelled) setWs(data);
      })
      .catch(() => {
        if (!cancelled) setWs(null);
      });
    return () => {
      cancelled = true;
    };
  }, [activeRecord]);

  const allFindings = useMemo(
    () => (ws ? (ws.findings as unknown as FindingItem[]) : []),
    [ws],
  );

  const findings = useMemo(
    () =>
      severity === "all" ? allFindings : allFindings.filter((f) => f.severity === severity),
    [allFindings, severity],
  );

  const counts = useMemo(
    () => ({
      total: allFindings.length,
      high: allFindings.filter((f) => f.severity === "high").length,
      medium: allFindings.filter((f) => f.severity === "medium").length,
      info: allFindings.filter((f) => f.severity === "info").length,
    }),
    [allFindings],
  );

  const ruleTitle = (ruleKey: string) => {
    const label = raw(`rule_labels.${ruleKey}`);
    return typeof label === "string" ? label : formatCategory(ruleKey);
  };

  const canChat = Boolean(
    activeRecord &&
      activeRecord.status === "approved" &&
      (activeRecord.clientToken ?? getClientToken(activeRecord.workspaceId)),
  );

  const [leadFinding, ...otherFindings] = findings;

  return (
    <AppShell pageTitle="AI Insights" breadcrumb="Detected Findings">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">AI Insights</h1>
            <p className="text-muted mt-0.5 text-sm">
              Deterministic financial findings ranked by severity with verified supporting figures.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            {records.length > 0 && (
              <select
                aria-label="Select workspace"
                value={activeRecord?.workspaceId ?? ""}
                onChange={(e) => setSelectedId(e.currentTarget.value)}
                className="border-line bg-surface h-9 rounded-xl border px-3 text-xs font-medium text-[#202126]"
              >
                {records.map((r) => (
                  <option key={r.workspaceId} value={r.workspaceId}>
                    {r.businessName} ({r.periodLabel})
                  </option>
                ))}
              </select>
            )}
            {canChat && (
              <Link
                href="/chat"
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-[#202126] px-3.5 text-xs font-semibold text-white transition-colors hover:bg-[#32343c]"
              >
                <MessageSquare className="h-3.5 w-3.5" />
                <span>Ask Finnova AI</span>
              </Link>
            )}
          </div>
        </div>

        {/* Severity Summary Strip */}
        {activeRecord && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { key: "all" as const, label: "All findings", value: counts.total, dot: "bg-[#202126]" },
              { key: "high" as const, label: "High priority", value: counts.high, dot: "bg-[#b43c3c]" },
              { key: "medium" as const, label: "Medium", value: counts.medium, dot: "bg-[#9a5226]" },
              { key: "info" as const, label: "Strengths & notes", value: counts.info, dot: "bg-[#245c3e]" },
            ].map((item) => {
              const active = severity === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setSeverity(item.key)}
                  className={`rounded-2xl border p-4 text-left transition-colors ${
                    active
                      ? "border-[#202126] bg-[#ffffff] shadow-2xs"
                      : "border-line bg-surface hover:bg-[#f2f1ec]/60"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className={`h-2 w-2 rounded-full ${item.dot}`} aria-hidden />
                    <span className="text-muted text-xs">{item.label}</span>
                  </div>
                  <p className="text-ink mt-2 text-2xl font-semibold tabular-nums">{item.value}</p>
                </button>
              );
            })}
          </div>
        )}

        {!activeRecord ? (
          <div className="border-line bg-surface rounded-2xl border p-12 text-center">
            <Sparkles className="text-muted mx-auto h-7 w-7" strokeWidth={1.75} />
            <p className="mt-3 text-sm font-semibold text-[#202126]">No insights generated yet</p>
            <p className="text-muted mx-auto mt-1 max-w-md text-xs">
              Upload a P&amp;L and Balance Sheet or run a synthetic business to detect cash leaks
              and margin shifts.
            </p>
            <Link
              href="/reports?mode=upload"
              className="mt-4 inline-block rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
            >
              Upload Financial Reports
            </Link>
          </div>
        ) : findings.length === 0 ? (
          <div className="border-line bg-surface rounded-2xl border p-8 text-center">
            <p className="text-ink text-sm font-medium">No findings in this severity filter</p>
            <button
              type="button"
              onClick={() => setSeverity("all")}
              className="text-teal mt-2 text-xs font-medium underline"
            >
              Show all findings
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Lead Priority Finding Spotlight */}
            {leadFinding && (
              <div className="border-line bg-surface rounded-2xl border p-6 shadow-2xs">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${severityDot(leadFinding.severity)}`}
                      aria-hidden
                    />
                    <div>
                      <p className="text-muted text-xs">Top priority finding</p>
                      <h2 className="text-ink text-lg font-semibold">
                        {ruleTitle(leadFinding.rule_key)}
                      </h2>
                    </div>
                  </div>
                  <span
                    className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize ${severityPill(
                      leadFinding.severity,
                    )}`}
                  >
                    {leadFinding.severity} priority
                  </span>
                </div>

                {ws && leadFinding.evidence && leadFinding.evidence.length > 0 && (
                  <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    {leadFinding.evidence.slice(0, 4).map((metricId) => {
                      const m = ws.metrics[metricId];
                      return (
                        <div
                          key={metricId}
                          className="border-line bg-paper rounded-xl border px-3.5 py-3"
                        >
                          <p className="text-muted truncate text-[11px]">{m?.label ?? metricId}</p>
                          <p className="text-ink mt-1 text-base font-semibold tabular-nums">
                            {m?.display ?? "—"}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                )}

                {leadFinding.assumptions && leadFinding.assumptions.length > 0 && (
                  <p className="text-muted mt-3 text-xs">{leadFinding.assumptions[0]}</p>
                )}

                <div className="border-line mt-4 flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                  <span className="text-muted text-xs">
                    {formatCategory(leadFinding.rule_key)}
                  </span>
                  <div className="flex items-center gap-4">
                    {canChat && (
                      <Link
                        href="/chat"
                        className="text-teal inline-flex items-center gap-1 text-xs font-semibold hover:underline"
                      >
                        <MessageSquare className="h-3.5 w-3.5" />
                        <span>Explain in Finnova AI</span>
                      </Link>
                    )}
                    <Link
                      href={`/w/${activeRecord.workspaceId}/review${
                        activeRecord.accountantToken ? `#t=${activeRecord.accountantToken}` : ""
                      }`}
                      className="text-ink inline-flex items-center gap-1 text-xs font-semibold hover:underline"
                    >
                      <span>Open in Memo Studio</span>
                      <ArrowUpRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              </div>
            )}

            {/* Remaining Findings Grid */}
            {otherFindings.length > 0 && (
              <div className="grid gap-4 md:grid-cols-2">
                {otherFindings.map((finding) => (
                  <div
                    key={finding.id}
                    className="border-line bg-surface flex flex-col justify-between rounded-2xl border p-5 shadow-2xs"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2">
                          <span
                            className={`h-2 w-2 shrink-0 rounded-full ${severityDot(finding.severity)}`}
                            aria-hidden
                          />
                          <h3 className="text-ink text-sm font-semibold">
                            {ruleTitle(finding.rule_key)}
                          </h3>
                        </div>
                        <span
                          className={`shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium capitalize ${severityPill(
                            finding.severity,
                          )}`}
                        >
                          {finding.severity}
                        </span>
                      </div>

                      {ws && finding.evidence && finding.evidence.length > 0 && (
                        <div className="mt-4 grid grid-cols-2 gap-2">
                          {finding.evidence.slice(0, 4).map((metricId) => {
                            const m = ws.metrics[metricId];
                            return (
                              <div
                                key={metricId}
                                className="border-line bg-paper rounded-xl border px-3 py-2"
                              >
                                <p className="text-muted truncate text-[11px]">
                                  {m?.label ?? metricId}
                                </p>
                                <p className="text-ink mt-0.5 text-sm font-semibold tabular-nums">
                                  {m?.display ?? "—"}
                                </p>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>

                    <div className="border-line mt-4 flex items-center justify-between border-t pt-3">
                      <span className="text-muted text-xs">{formatCategory(finding.rule_key)}</span>
                      <Link
                        href={`/w/${activeRecord.workspaceId}/review${
                          activeRecord.accountantToken ? `#t=${activeRecord.accountantToken}` : ""
                        }`}
                        className="text-ink inline-flex items-center gap-1 text-xs font-semibold hover:underline"
                      >
                        <span>Open in Memo Studio</span>
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
