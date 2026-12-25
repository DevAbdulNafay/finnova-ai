"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUpRight,
  FileText,
  Lock,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { ChatBox } from "@/components/client/chat-box";
import { getClientView, type ClientView } from "@/lib/api";
import { useCopy } from "@/lib/copy";
import { useAuth } from "@/lib/auth-context";
import { getClientToken } from "@/lib/token";

const QUICK_PROMPTS = [
  {
    label: "Executive health breakdown",
    prompt: "Give me a full breakdown of our financial health and top priorities.",
  },
  {
    label: "Cash flow & recovery levers",
    prompt: "Why is cash changing and what levers can free up cash fastest?",
  },
  {
    label: "Margin & cost pressure",
    prompt: "How is our gross margin trending and which costs grew faster than sales?",
  },
  {
    label: "Action plan for next month",
    prompt: "Based on our approved memo, what should we focus on first next month?",
  },
];

export function ChatWorkspaceView() {
  const { records, recordsLoading } = useAuth();
  const { t } = useCopy();
  const [invalid, setInvalid] = useState<string | null>(null);
  const [pendingPrompt, setPendingPrompt] = useState<{ id: number; text: string } | null>(null);
  const [clientData, setClientData] = useState<ClientView | null>(null);
  const promptSeqRef = useRef(0);

  const approved = useMemo(
    () =>
      records
        .map((r) => ({ ...r, clientToken: r.clientToken ?? getClientToken(r.workspaceId) }))
        .filter((r) => r.status === "approved" && r.clientToken),
    [records],
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const active = approved.find((r) => r.workspaceId === selectedId) ?? approved[0] ?? null;

  useEffect(() => {
    let cancelled = false;
    if (!active?.clientToken || typeof getClientView !== "function") {
      return;
    }
    getClientView(active.workspaceId, active.clientToken)
      .then((view) => {
        if (!cancelled) setClientData(view);
      })
      .catch(() => {
        if (!cancelled) setClientData(null);
      });
    return () => {
      cancelled = true;
    };
  }, [active?.workspaceId, active?.clientToken]);

  const contextKpis = useMemo(() => {
    const metrics = clientData?.metrics;
    if (!metrics) return [];
    const wantedKeys = [
      "revenue.l3m",
      "gross_margin_pct.l3m",
      "cash.last",
      "cash_cover_weeks.last",
    ];
    const list = Object.values(metrics);
    const picked = wantedKeys
      .map((key) => list.find((m) => m.key === key && m.display))
      .filter((m): m is NonNullable<typeof m> => Boolean(m));
    return picked.length > 0 ? picked : list.filter((m) => m.display).slice(0, 4);
  }, [clientData]);

  const headlineText =
    clientData?.memo?.claims?.find((c) => c.id === "headline")?.text ??
    clientData?.memo?.claims?.[0]?.text ??
    null;

  function triggerPrompt(text: string) {
    promptSeqRef.current += 1;
    setPendingPrompt({ id: promptSeqRef.current, text });
  }

  return (
    <AppShell pageTitle="AI Chat" breadcrumb="Finnova AI Studio">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">
              Finnova AI Financial Studio
            </h1>
            <p className="text-muted mt-0.5 text-sm">
              {t("ui.client.chat_description")}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            {approved.length > 0 && (
              <select
                aria-label="Select approved client"
                value={active?.workspaceId ?? ""}
                onChange={(e) => {
                  setClientData(null);
                  setSelectedId(e.currentTarget.value);
                }}
                className="border-line bg-surface h-9 rounded-xl border px-3 text-xs font-medium text-[#202126]"
              >
                {approved.map((r) => (
                  <option key={r.workspaceId} value={r.workspaceId}>
                    {r.businessName} ({r.periodLabel})
                  </option>
                ))}
              </select>
            )}
            {active?.accountantToken && (
              <Link
                href={`/w/${active.workspaceId}/review#t=${active.accountantToken}`}
                className="border-line bg-surface inline-flex h-9 items-center gap-1.5 rounded-xl border px-3.5 text-xs font-medium text-[#202126] transition-colors hover:bg-[#f2f1ec]"
              >
                <FileText className="h-3.5 w-3.5 text-[#686b78]" />
                <span>Memo Studio</span>
                <ArrowUpRight className="h-3.5 w-3.5 text-[#686b78]" />
              </Link>
            )}
          </div>
        </div>

        {recordsLoading ? (
          <p role="status" className="text-muted py-12 text-center text-sm">
            {t("ui.loading")}
          </p>
        ) : !active || !active.clientToken ? (
          <div className="border-line bg-surface rounded-2xl border p-8 sm:p-12">
            <div className="mx-auto max-w-lg text-center">
              <span className="bg-paper border-line mx-auto flex h-11 w-11 items-center justify-center rounded-xl border text-[#686b78]">
                <Lock className="h-5 w-5" strokeWidth={1.75} />
              </span>
              <p className="mt-4 text-base font-semibold text-[#202126]">
                Approve a memo to unlock AI Chat
              </p>
              <p className="text-muted mt-1.5 text-sm leading-relaxed">
                By design, client Q&amp;A chat is locked by the API until an accountant approves the
                financial memo so every figure cited in chat is verified.
              </p>

              <div className="border-line bg-paper mt-6 grid gap-3 rounded-xl border p-4 text-left sm:grid-cols-3">
                <div>
                  <p className="text-muted font-mono text-[11px]">Step 1</p>
                  <p className="text-ink mt-0.5 text-xs font-semibold">Upload report</p>
                  <p className="text-muted mt-0.5 text-[11px]">Add P&amp;L &amp; Balance Sheet</p>
                </div>
                <div>
                  <p className="text-muted font-mono text-[11px]">Step 2</p>
                  <p className="text-ink mt-0.5 text-xs font-semibold">Approve memo</p>
                  <p className="text-muted mt-0.5 text-[11px]">Lock verified figures</p>
                </div>
                <div>
                  <p className="text-muted font-mono text-[11px]">Step 3</p>
                  <p className="text-ink mt-0.5 text-xs font-semibold">Ask Finnova AI</p>
                  <p className="text-muted mt-0.5 text-[11px]">Grounded RAG Q&amp;A</p>
                </div>
              </div>

              <div className="mt-6 flex flex-wrap justify-center gap-2.5">
                <Link
                  href="/approvals"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#202126] px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#32343c]"
                >
                  <MessageSquare className="h-3.5 w-3.5" />
                  <span>Review Pending Approvals</span>
                </Link>
                <Link
                  href="/reports?mode=upload"
                  className="border-line bg-surface inline-flex items-center gap-1.5 rounded-xl border px-4 py-2.5 text-xs font-semibold text-[#202126] transition-colors hover:bg-[#f2f1ec]"
                >
                  <Upload className="h-3.5 w-3.5" />
                  <span>Upload Financial Report</span>
                </Link>
              </div>
            </div>
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Primary Conversation Studio (8 cols) */}
            <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs sm:p-6 lg:col-span-8">
              {invalid === active.clientToken ? (
                <div role="alert" className="space-y-3 py-6 text-center">
                  <p className="text-sm text-[#202126]">{t("ui.client.chat_unavailable")}</p>
                  <Link className="text-teal text-sm font-medium underline" href="/reports">
                    {t("ui.client.chat_reports")}
                  </Link>
                </div>
              ) : (
                <ChatBox
                  key={active.workspaceId}
                  workspaceId={active.workspaceId}
                  token={active.clientToken}
                  businessName={active.businessName}
                  pendingPrompt={pendingPrompt}
                  onPendingConsumed={() => setPendingPrompt(null)}
                  onNotFound={() => setInvalid(active.clientToken)}
                />
              )}
            </div>

            {/* Grounded Ledger Context Rail (4 cols) */}
            <aside className="space-y-4 lg:col-span-4">
              {/* Client & Verification Card */}
              <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-muted text-xs">Active workspace</p>
                    <h2 className="text-ink mt-0.5 text-base font-semibold">
                      {active.businessName}
                    </h2>
                    <p className="text-muted text-xs">{active.periodLabel}</p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-md bg-[#e5efe7] px-2 py-0.5 text-[11px] font-medium text-[#245c3e]">
                    <ShieldCheck className="h-3 w-3" />
                    Approved
                  </span>
                </div>

                {headlineText && (
                  <p className="border-line bg-paper text-ink mt-4 rounded-xl border p-3 text-xs leading-relaxed">
                    {headlineText}
                  </p>
                )}

                <div className="mt-4 grid grid-cols-2 gap-2.5">
                  {contextKpis.length > 0 ? (
                    contextKpis.map((m) => (
                      <div
                        key={m.key}
                        className="border-line bg-paper rounded-xl border px-3 py-2.5"
                      >
                        <p className="text-muted truncate text-[11px]">{m.label}</p>
                        <p className="text-ink mt-0.5 text-sm font-semibold tabular-nums">
                          {m.display}
                        </p>
                      </div>
                    ))
                  ) : (
                    <>
                      <div className="border-line bg-paper rounded-xl border px-3 py-2.5">
                        <p className="text-muted truncate text-[11px]">
                          {active.headlineMetricLabel}
                        </p>
                        <p className="text-ink mt-0.5 text-sm font-semibold tabular-nums">
                          {active.headlineMetricValue}
                        </p>
                      </div>
                      <div className="border-line bg-paper rounded-xl border px-3 py-2.5">
                        <p className="text-muted truncate text-[11px]">Detected findings</p>
                        <p className="text-ink mt-0.5 text-sm font-semibold tabular-nums">
                          {active.findingsCount}
                        </p>
                      </div>
                    </>
                  )}
                </div>
              </div>

              {/* 1-Click Diagnostic Prompts */}
              <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs">
                <div className="flex items-center gap-2">
                  <Sparkles className="text-teal h-4 w-4" strokeWidth={1.75} />
                  <h3 className="text-ink text-sm font-semibold">Quick diagnostics</h3>
                </div>
                <p className="text-muted mt-1 text-xs">
                  Run a grounded analysis against this business&apos;s verified metrics and what-if
                  recovery levers.
                </p>
                <div className="mt-3 space-y-2">
                  {QUICK_PROMPTS.map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      onClick={() => triggerPrompt(item.prompt)}
                      className="border-line bg-paper hover:border-teal/60 hover:bg-teal-soft/40 flex w-full items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-left text-xs font-medium text-[#202126] transition-colors"
                    >
                      <span>{item.label}</span>
                      <ArrowUpRight className="text-muted h-3.5 w-3.5 shrink-0" />
                    </button>
                  ))}
                </div>
              </div>
            </aside>
          </div>
        )}
      </div>
    </AppShell>
  );
}
