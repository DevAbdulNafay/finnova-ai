"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  FileText,
  FolderOpen,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/lib/auth-context";
import type { UserDocumentRecord } from "@/lib/records";

type StatusFilter = "all" | "draft" | "approved";

export function DocumentsView() {
  const { user, records, recordsLoading, removeDocumentRecord } = useAuth();
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const counts = useMemo(
    () => ({
      all: records.length,
      draft: records.filter((r) => r.status === "draft").length,
      approved: records.filter((r) => r.status === "approved").length,
      highAlerts: records.reduce((acc, r) => acc + (r.highFindingsCount || 0), 0),
    }),
    [records],
  );

  const visible = records.filter((rec) => {
    if (filter !== "all" && rec.status !== filter) return false;
    const text = `${rec.businessName} ${rec.periodLabel} ${rec.workspaceId}`.toLowerCase();
    return text.includes(query.trim().toLowerCase());
  });

  const selected: UserDocumentRecord | undefined =
    visible.find((r) => r.workspaceId === selectedId) ?? visible[0];

  const activeFilters = (filter !== "all" ? 1 : 0) + (query.trim() ? 1 : 0);

  return (
    <AppShell>
      <div className="mx-auto max-w-[1280px] space-y-6 px-4 pt-5 pb-12">
        {/* Title Row */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <Link
              href="/"
              aria-label="Back to home"
              className="bg-surface border-line text-ink hover:border-accent flex h-10 w-10 items-center justify-center rounded-full border shadow-2xs transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <div>
              <h1 className="text-ink text-2xl font-bold tracking-tight sm:text-3xl">
                Documents &amp; Memos
              </h1>
              <p className="text-muted mt-0.5 text-sm">
                {user
                  ? `Synced to ${user.email} via Firebase Firestore`
                  : "Saved locally in browser · Sign in to sync across devices"}
              </p>
            </div>
          </div>

          <Link
            href="/"
            className="bg-accent text-on-accent hover:bg-accent/90 flex h-10 items-center gap-1.5 rounded-full px-5 text-xs font-semibold shadow-sm transition-colors sm:text-sm"
          >
            <Plus className="h-4 w-4" />
            Create a memo
          </Link>
        </div>

        {/* 4-Column Summary Row (FINNOVA Card Style) */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="bg-surface border-line rounded-3xl border p-5 shadow-sm">
            <div className="flex items-start justify-between">
              <p className="text-ink text-sm font-medium">Total Documents</p>
              <span className="bg-accent-soft text-accent flex h-8 w-8 items-center justify-center rounded-full">
                <FolderOpen className="h-4 w-4" />
              </span>
            </div>
            <p className="text-ink mt-3 text-3xl font-bold tabular-nums">{counts.all}</p>
            <p className="text-muted mt-1 text-xs">Financial memo workspaces</p>
          </div>

          <div className="bg-surface border-line rounded-3xl border p-5 shadow-sm">
            <div className="flex items-start justify-between">
              <p className="text-ink text-sm font-medium">Approved &amp; Shared</p>
              <span className="bg-verified-soft text-verified flex h-8 w-8 items-center justify-center rounded-full">
                <CheckCircle2 className="h-4 w-4" />
              </span>
            </div>
            <p className="text-ink mt-3 text-3xl font-bold tabular-nums">{counts.approved}</p>
            <p className="text-muted mt-1 text-xs">Client portal unlocked</p>
          </div>

          <div className="bg-surface border-line rounded-3xl border p-5 shadow-sm">
            <div className="flex items-start justify-between">
              <p className="text-ink text-sm font-medium">Pending Review</p>
              <span className="bg-caution-soft text-caution flex h-8 w-8 items-center justify-center rounded-full">
                <Clock className="h-4 w-4" />
              </span>
            </div>
            <p className="text-ink mt-3 text-3xl font-bold tabular-nums">{counts.draft}</p>
            <p className="text-muted mt-1 text-xs">Awaiting accountant sign-off</p>
          </div>

          <div className="bg-surface border-line rounded-3xl border p-5 shadow-sm">
            <div className="flex items-start justify-between">
              <p className="text-ink text-sm font-medium">High-Severity Alerts</p>
              <span className="bg-danger-soft text-danger flex h-8 w-8 items-center justify-center rounded-full">
                <AlertTriangle className="h-4 w-4" />
              </span>
            </div>
            <p className="text-ink mt-3 text-3xl font-bold tabular-nums">{counts.highAlerts}</p>
            <p className="text-muted mt-1 text-xs">Across all saved memos</p>
          </div>
        </div>

        {/* Filter Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-2 pr-1">
              <SlidersHorizontal className="text-ink h-4 w-4" />
              <span className="text-ink text-xs font-semibold">Active filters</span>
              <span className="bg-dark text-on-dark flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-semibold">
                {activeFilters}
              </span>
            </div>
            <select
              aria-label="Filter documents by status"
              value={filter}
              onChange={(e) => setFilter(e.currentTarget.value as StatusFilter)}
              className="bg-surface border-line text-ink rounded-full border px-4 py-2 text-xs font-medium shadow-2xs outline-none focus:border-accent"
            >
              <option value="all">All statuses ({counts.all})</option>
              <option value="draft">Draft ({counts.draft})</option>
              <option value="approved">Approved ({counts.approved})</option>
            </select>
          </div>

          <label className="bg-surface border-line flex w-full items-center gap-2 rounded-full border px-4 py-2 shadow-2xs sm:w-64">
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.currentTarget.value)}
              placeholder="Search business or period..."
              className="text-ink placeholder:text-muted w-full bg-transparent text-xs outline-none"
            />
            <Search className="text-muted h-3.5 w-3.5 shrink-0" />
          </label>
        </div>

        {/* FINNOVA Dark Master-Detail Panel */}
        <div className="bg-dark text-on-dark relative overflow-hidden rounded-[28px] shadow-xl">
          <div className="flex justify-center">
            <div className="bg-surface inline-flex items-center gap-1 rounded-b-3xl px-3 py-2 shadow-md">
              {(
                [
                  { key: "all", label: "All Memos", count: counts.all },
                  { key: "draft", label: "Draft", count: counts.draft },
                  { key: "approved", label: "Approved", count: counts.approved },
                ] as const
              ).map((tab) => {
                const active = filter === tab.key;
                return (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setFilter(tab.key)}
                    className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium whitespace-nowrap transition-all ${
                      active ? "bg-accent text-on-accent shadow-sm" : "text-ink hover:bg-surface-2"
                    }`}
                  >
                    <span>{tab.label}</span>
                    <span
                      className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                        active ? "bg-white/20 text-white" : "bg-surface-2 text-muted"
                      }`}
                    >
                      {tab.count}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid gap-6 p-6 lg:grid-cols-[1fr_1.35fr]">
            {/* Left Master List */}
            <div>
              <h2 className="mb-4 text-base font-semibold tracking-tight">Saved Workspaces</h2>
              {recordsLoading ? (
                <p className="text-on-dark/60 text-sm">Loading records...</p>
              ) : visible.length === 0 ? (
                <div className="bg-dark-2 rounded-2xl p-6 text-center">
                  <p className="text-on-dark/75 text-sm">
                    No saved documents yet. Generate a demo or upload your P&amp;L and Balance Sheet.
                  </p>
                  <Link
                    href="/"
                    className="bg-accent text-on-accent mt-4 inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Create first memo
                  </Link>
                </div>
              ) : (
                <ul className="space-y-2.5">
                  {visible.map((rec) => {
                    const active = rec.workspaceId === selected?.workspaceId;
                    return (
                      <li key={rec.workspaceId}>
                        <button
                          type="button"
                          onClick={() => setSelectedId(rec.workspaceId)}
                          className={`flex w-full items-center gap-3 rounded-2xl px-3.5 py-3 text-left transition-all ${
                            active
                              ? "bg-accent text-on-accent shadow-lg"
                              : "bg-dark-2/70 hover:bg-dark-2 text-on-dark"
                          }`}
                        >
                          <span
                            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                              active ? "bg-white/20 text-white" : "bg-white/10 text-on-dark"
                            }`}
                          >
                            <FileText className="h-4 w-4" />
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-semibold">{rec.businessName}</p>
                            <p
                              className={`truncate text-[11px] ${
                                active ? "text-white/75" : "text-on-dark/55"
                              }`}
                            >
                              {rec.periodLabel} · {rec.findingsCount} findings
                            </p>
                          </div>
                          <span
                            className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                              active
                                ? "bg-white text-ink"
                                : rec.status === "approved"
                                  ? "bg-verified-soft text-verified"
                                  : "bg-white/10 text-on-dark/80"
                            }`}
                          >
                            {rec.status === "approved" ? "Approved" : "Draft"}
                          </span>
                          <span className="hidden shrink-0 text-xs font-semibold tabular-nums sm:block">
                            {rec.headlineMetricValue}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            {/* Right Detail Card */}
            {selected && (
              <div className="flex flex-col justify-between rounded-3xl bg-gradient-to-br from-[#6b4eff] via-[#5e46e8] to-[#4e38d4] p-6 text-white shadow-lg">
                <div>
                  <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/15 pb-4">
                    <div>
                      <p className="text-[11px] font-medium uppercase tracking-wider text-white/70">
                        Workspace Record
                      </p>
                      <div className="mt-1 flex items-center gap-2.5">
                        <h3 className="text-xl font-bold tracking-tight">{selected.businessName}</h3>
                        <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-xs font-medium">
                          {selected.status === "approved" ? "Approved" : "Draft"}
                        </span>
                      </div>
                    </div>
                    <div className="text-right text-xs">
                      <p className="text-white/65">Period</p>
                      <p className="mt-0.5 font-semibold">{selected.periodLabel}</p>
                    </div>
                  </div>

                  <div className="mt-5 grid gap-3 sm:grid-cols-2">
                    <div className="rounded-2xl bg-white/12 p-4">
                      <div className="flex items-start justify-between">
                        <span className="text-lg font-bold tabular-nums">
                          {selected.headlineMetricValue}
                        </span>
                        <ArrowUpRight className="h-4 w-4 text-white/75" />
                      </div>
                      <p className="mt-2 text-xs text-white/80">{selected.headlineMetricLabel}</p>
                    </div>

                    <div className="rounded-2xl bg-white/12 p-4">
                      <div className="flex items-start justify-between">
                        <span className="text-lg font-bold tabular-nums">
                          {selected.findingsCount} findings
                        </span>
                        <ArrowUpRight className="h-4 w-4 text-white/75" />
                      </div>
                      <p className="mt-2 text-xs text-white/80">
                        {selected.highFindingsCount} high-severity
                      </p>
                    </div>
                  </div>
                </div>

                <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-white/15 pt-4">
                  <div className="text-xs text-white/75">
                    Updated {new Date(selected.updatedAt).toLocaleDateString()}
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void removeDocumentRecord(selected.workspaceId)}
                      title="Remove from saved records"
                      aria-label="Remove from saved records"
                      className="flex h-10 w-10 items-center justify-center rounded-full bg-white/15 text-white transition-colors hover:bg-white/25"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>

                    {selected.status === "approved" && selected.clientToken && (
                      <Link
                        href={`/c/${selected.workspaceId}#t=${selected.clientToken}`}
                        className="rounded-full bg-white/20 px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-white/30"
                      >
                        Client Portal
                      </Link>
                    )}

                    <Link
                      href={`/w/${selected.workspaceId}/review${
                        selected.accountantToken ? `#t=${selected.accountantToken}` : ""
                      }`}
                      className="rounded-full bg-white px-5 py-2.5 text-xs font-semibold text-[#14142b] shadow-sm transition-transform hover:scale-[1.02]"
                    >
                      Open Dashboard
                    </Link>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
