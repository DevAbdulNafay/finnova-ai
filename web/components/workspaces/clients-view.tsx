"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowUpRight, Building2, CheckCircle2, Clock, Plus, Search } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/lib/auth-context";
import type { UserDocumentRecord } from "@/lib/records";

export function ClientsView() {
  const { records } = useAuth();
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "approved" | "draft">("all");
  const [selectedName, setSelectedName] = useState<string | null>(null);

  const clients = useMemo(() => {
    const map = new Map<string, UserDocumentRecord[]>();
    for (const rec of records) {
      const key = rec.businessName.trim() || "Untitled Business";
      const list = map.get(key) ?? [];
      list.push(rec);
      map.set(key, list);
    }
    return Array.from(map.entries()).map(([name, docs]) => ({
      name,
      docs,
      latest: docs[0],
      approvedCount: docs.filter((d) => d.status === "approved").length,
      draftCount: docs.filter((d) => d.status === "draft").length,
    }));
  }, [records]);

  const visible = clients.filter((c) => {
    if (statusFilter === "approved" && c.approvedCount === 0) return false;
    if (statusFilter === "draft" && c.draftCount === 0) return false;
    return c.name.toLowerCase().includes(query.trim().toLowerCase());
  });

  const selected = visible.find((c) => c.name === selectedName) ?? visible[0];

  return (
    <AppShell pageTitle="Clients" breadcrumb="Directory">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">
              Client Directory
            </h1>
            <p className="text-muted text-sm">
              Manage businesses, reporting history, and financial health across your practice.
            </p>
          </div>
          <Link
            href="/reports"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Client Report
          </Link>
        </div>

        {/* Search & Filters */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            {(["all", "approved", "draft"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setStatusFilter(tab)}
                className={`rounded-xl px-3.5 py-1.5 text-xs font-medium capitalize transition-colors ${
                  statusFilter === tab
                    ? "bg-[#202126] text-white"
                    : "border-line bg-surface text-muted border hover:text-[#202126]"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>

          <label className="border-line bg-surface flex w-full items-center gap-2 rounded-xl border px-3 py-2 sm:w-64">
            <Search className="text-muted h-3.5 w-3.5" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.currentTarget.value)}
              placeholder="Search client name..."
              className="w-full bg-transparent text-xs outline-none"
            />
          </label>
        </div>

        {visible.length === 0 ? (
          <div className="border-line bg-surface rounded-3xl border p-12 text-center">
            <Building2 className="text-muted mx-auto h-8 w-8" />
            <p className="mt-3 text-sm font-semibold text-[#202126]">No clients found</p>
            <p className="text-muted mt-1 text-xs">
              Upload a client&apos;s P&amp;L and Balance Sheet to create their first workspace.
            </p>
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[1fr_1.4fr]">
            {/* Left Client List */}
            <div className="border-line bg-surface rounded-3xl border p-4 shadow-2xs">
              <ul className="space-y-2">
                {visible.map((client) => {
                  const active = client.name === selected?.name;
                  return (
                    <li key={client.name}>
                      <button
                        type="button"
                        onClick={() => setSelectedName(client.name)}
                        className={`flex w-full items-center justify-between rounded-2xl px-4 py-3 text-left transition-colors ${
                          active
                            ? "bg-[#e9e5f4] text-[#202126]"
                            : "hover:bg-[#f8f7f4] text-[#202126]"
                        }`}
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold">{client.name}</p>
                          <p className="text-muted text-xs">
                            {client.docs.length} report{client.docs.length === 1 ? "" : "s"} · Latest{" "}
                            {client.latest.periodLabel}
                          </p>
                        </div>
                        <span className="text-xs font-semibold tabular-nums">
                          {client.latest.headlineMetricValue}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>

            {/* Right Client Detail */}
            {selected && (
              <div className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
                <div className="border-line flex flex-wrap items-start justify-between gap-4 border-b pb-4">
                  <div>
                    <p className="text-muted text-xs font-medium uppercase">Client Profile</p>
                    <h2 className="mt-1 text-xl font-semibold text-[#202126]">{selected.name}</h2>
                  </div>
                  <div className="flex gap-2">
                    <span className="rounded-full bg-[#e5efe7] px-3 py-1 text-xs font-medium text-[#245c3e]">
                      {selected.approvedCount} approved
                    </span>
                    <span className="rounded-full bg-[#f8e8df] px-3 py-1 text-xs font-medium text-[#8c4a2f]">
                      {selected.draftCount} draft
                    </span>
                  </div>
                </div>

                <h3 className="mt-5 mb-3 text-xs font-semibold uppercase tracking-wider text-[#686b78]">
                  Reporting History
                </h3>
                <ul className="space-y-2.5">
                  {selected.docs.map((doc) => (
                    <li
                      key={doc.workspaceId}
                      className="border-line flex flex-wrap items-center justify-between gap-3 rounded-2xl border bg-[#f8f7f4] px-4 py-3"
                    >
                      <div>
                        <p className="text-sm font-semibold text-[#202126]">{doc.periodLabel}</p>
                        <p className="text-muted text-xs">
                          {doc.findingsCount} findings ({doc.highFindingsCount} high) ·{" "}
                          {doc.headlineMetricLabel}: {doc.headlineMetricValue}
                        </p>
                      </div>
                      <div className="flex items-center gap-2.5">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                            doc.status === "approved"
                              ? "bg-[#e5efe7] text-[#245c3e]"
                              : "bg-[#f8e8df] text-[#8c4a2f]"
                          }`}
                        >
                          {doc.status === "approved" ? (
                            <CheckCircle2 className="h-3 w-3" />
                          ) : (
                            <Clock className="h-3 w-3" />
                          )}
                          {doc.status === "approved" ? "Approved" : "In Review"}
                        </span>
                        <Link
                          href={`/w/${doc.workspaceId}/review${
                            doc.accountantToken ? `#t=${doc.accountantToken}` : ""
                          }`}
                          className="inline-flex items-center gap-1 rounded-xl bg-[#202126] px-3 py-1.5 text-xs font-semibold text-white"
                        >
                          Open <ArrowUpRight className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
