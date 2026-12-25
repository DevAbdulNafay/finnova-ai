"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowUpRight, CheckCircle2, FileText, Link2, Plus, Printer, Search, SlidersHorizontal } from "lucide-react";

import type { MetricView } from "@/lib/api";
import { useCopy } from "@/lib/copy";

export interface PanelFinding {
  id: string;
  rule_key: string;
  severity: string;
  evidence?: string[];
  assumptions?: string[];
}

type Filter = "all" | "high" | "medium" | "info";

const DOT: Record<string, string> = {
  high: "bg-danger",
  medium: "bg-caution",
  info: "bg-verified",
};

/**
 * FINNOVA-exact Master-Detail Dark Panel with:
 * - Top pill filter bar ("Active filters (N)", severity dropdown, search input)
 * - Notched floating white tab bar centered on the top edge of the dark panel
 * - Dark left master list (active item highlighted in solid #6b4eff violet pill)
 * - Rich violet-indigo right detail card with glassmorphic metric sub-cards,
 *   dashed "+ Verifier Lab" card, and crisp white CTA pill button.
 */
export function FindingsPanel({
  findings,
  metrics,
  businessName = "Workspace",
  workspaceId,
  token,
  onApprove,
}: {
  findings: PanelFinding[];
  metrics: Record<string, MetricView>;
  businessName?: string;
  workspaceId?: string;
  token?: string | null;
  onApprove: () => void;
}) {
  const { t, raw } = useCopy();

  const titleOf = (finding: PanelFinding) => {
    const label = raw(`rule_labels.${finding.rule_key}`);
    return typeof label === "string" ? label : finding.rule_key;
  };

  const evidenceItem = (id: string) => {
    const metric = metrics[id];
    return {
      label: metric ? metric.label : id,
      value: metric?.display ?? "—",
    };
  };

  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState(false);

  const counts = useMemo(
    () => ({
      all: findings.length,
      high: findings.filter((f) => f.severity === "high").length,
      medium: findings.filter((f) => f.severity === "medium").length,
      info: findings.filter((f) => f.severity === "info").length,
    }),
    [findings],
  );

  const activeFiltersCount = (filter !== "all" ? 1 : 0) + (query.trim() ? 1 : 0);

  const visible = findings.filter((finding) => {
    if (filter !== "all" && finding.severity !== filter) return false;
    const text = `${titleOf(finding)} ${finding.rule_key} ${finding.id}`.toLowerCase();
    return text.includes(query.trim().toLowerCase());
  });
  const selected = visible.find((f) => f.id === selectedId) ?? visible[0];

  const tabs: { key: Filter; label: string }[] = [
    { key: "all", label: t("ui.dashboard.tab_all") },
    { key: "high", label: t("ui.dashboard.severity_high") },
    { key: "medium", label: t("ui.dashboard.severity_medium") },
    { key: "info", label: t("ui.dashboard.severity_info") },
  ];

  const labHref = workspaceId
    ? `/w/${workspaceId}/lab${token ? `#t=${token}` : ""}`
    : "/how-it-works";

  return (
    <div className="space-y-4">
      {/* FINNOVA-style Filter & Search Bar Row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-2 pr-1">
            <SlidersHorizontal className="text-ink h-4 w-4" />
            <span className="text-ink text-xs font-semibold">Active filters</span>
            <span className="bg-dark text-on-dark flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-semibold">
              {activeFiltersCount}
            </span>
          </div>

          <select
            aria-label="Filter by severity"
            value={filter}
            onChange={(e) => setFilter(e.currentTarget.value as Filter)}
            className="bg-surface border-line text-ink rounded-full border px-4 py-2 text-xs font-medium shadow-2xs outline-none focus:border-accent"
          >
            <option value="all">All severities ({counts.all})</option>
            <option value="high">High ({counts.high})</option>
            <option value="medium">Medium ({counts.medium})</option>
            <option value="info">Info ({counts.info})</option>
          </select>

          {activeFiltersCount > 0 && (
            <button
              type="button"
              onClick={() => {
                setFilter("all");
                setQuery("");
              }}
              className="text-accent hover:underline text-xs font-medium"
            >
              Reset
            </button>
          )}
        </div>

        <label className="bg-surface border-line flex w-full items-center gap-2 rounded-full border px-4 py-2 shadow-2xs sm:w-64">
          <span className="sr-only">{t("ui.dashboard.search_label")}</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.currentTarget.value)}
            placeholder={t("ui.dashboard.search_placeholder")}
            className="text-ink placeholder:text-muted w-full bg-transparent text-xs outline-none"
          />
          <Search className="text-muted h-3.5 w-3.5 shrink-0" />
        </label>
      </div>

      {/* Dark Split Container with Floating Notched Top Tab Bar */}
      <div className="bg-dark text-on-dark relative overflow-hidden rounded-[28px] shadow-xl">
        {/* Centered Floating White Tab Switcher (FINNOVA signature notch) */}
        <div className="flex justify-center">
          <div className="bg-surface inline-flex items-center gap-1 rounded-b-3xl px-3 py-2 shadow-md">
            {tabs.map((tab) => {
              const active = filter === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setFilter(tab.key)}
                  aria-pressed={active}
                  className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium whitespace-nowrap transition-all ${
                    active
                      ? "bg-accent text-on-accent shadow-sm"
                      : "text-ink hover:bg-surface-2"
                  }`}
                >
                  <span>{tab.label}</span>
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                      active ? "bg-white/20 text-white" : "bg-surface-2 text-muted"
                    }`}
                  >
                    {counts[tab.key]}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Two-column Master-Detail Body */}
        <div className="grid gap-6 p-6 lg:grid-cols-[1fr_1.35fr]">
          {/* Left Master List */}
          <div className="flex flex-col">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold tracking-tight">
                {t("ui.dashboard.findings_title")}
              </h2>
              <span className="text-on-dark/50 text-xs">{visible.length} shown</span>
            </div>

            {visible.length === 0 ? (
              <p className="text-on-dark/70 mt-4 text-sm">{t("ui.dashboard.no_match")}</p>
            ) : (
              <ul
                className="space-y-2.5"
                role="listbox"
                aria-label={t("ui.dashboard.findings_title")}
              >
                {visible.map((finding, idx) => {
                  const active = finding.id === selected?.id;
                  const firstMetric = finding.evidence?.[0]
                    ? evidenceItem(finding.evidence[0])
                    : null;
                  return (
                    <li key={finding.id}>
                      <button
                        type="button"
                        role="option"
                        aria-selected={active}
                        onClick={() => setSelectedId(finding.id)}
                        className={`flex w-full items-center gap-3 rounded-2xl px-3.5 py-3 text-left transition-all ${
                          active
                            ? "bg-[#e9e5f4] text-[#202126] shadow-sm"
                            : "bg-dark-2/70 hover:bg-dark-2 text-on-dark"
                        }`}
                      >
                        <span
                          aria-hidden
                          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                            active ? "bg-[#202126]/10 text-[#202126]" : "bg-white/5 text-on-dark"
                          }`}
                        >
                          <span
                            className={`h-2.5 w-2.5 rounded-full ${
                              active ? "bg-[#202126]" : DOT[finding.severity] ?? "bg-muted"
                            }`}
                          />
                        </span>

                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-semibold">{titleOf(finding)}</p>
                          <p
                            className={`truncate text-[11px] ${
                              active ? "text-[#4b3f72]" : "text-on-dark/50"
                            }`}
                          >
                            # FND-{String(idx + 1).padStart(3, "0")} ·{" "}
                            {finding.evidence?.length ?? 0} metrics
                          </p>
                        </div>

                        <span
                          className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                            active
                              ? "bg-white text-ink"
                              : "bg-white/10 text-on-dark/80"
                          }`}
                        >
                          {t(`ui.dashboard.severity_${finding.severity}`)}
                        </span>

                        {firstMetric && (
                          <span className="hidden shrink-0 text-right text-xs font-semibold tabular-nums sm:block">
                            {firstMetric.value}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {/* Right Charcoal-Lavender Detail Card */}
          {selected && (
            <div className="flex flex-col justify-between rounded-3xl bg-[#282a32] border border-white/10 p-6 text-white shadow-lg">
              <div>
                {/* Header Metadata Row */}
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/15 pb-4">
                  <div>
                    <p className="text-[11px] font-medium uppercase tracking-wider text-white/70">
                      {t("ui.dashboard.details_title")}
                    </p>
                    <div className="mt-1 flex items-center gap-2.5">
                      <h3 className="text-xl font-bold tracking-tight">{titleOf(selected)}</h3>
                      <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-xs font-medium">
                        {t(`ui.dashboard.severity_${selected.severity}`)}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-5 text-xs">
                    <div>
                      <p className="text-white/65">Business</p>
                      <p className="mt-0.5 flex items-center gap-1.5 font-semibold">
                        <FileText className="h-3.5 w-3.5" />
                        {businessName}
                      </p>
                    </div>
                    <div>
                      <p className="text-white/65">Verification</p>
                      <p className="mt-0.5 flex items-center gap-1 font-semibold">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Numbers-locked
                      </p>
                    </div>
                  </div>
                </div>

                {/* Glassmorphic Evidence Sub-Cards */}
                <div className="mt-5 grid gap-3 sm:grid-cols-2">
                  {(selected.evidence ?? []).slice(0, 3).map((id, index) => {
                    const item = evidenceItem(id);
                    return (
                      <div
                        key={`${id}-${index}`}
                        className="flex flex-col justify-between rounded-2xl bg-white/12 p-4 backdrop-blur-xs transition-colors hover:bg-white/18"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="text-lg font-bold tracking-tight tabular-nums">
                            {item.value}
                          </span>
                          <ArrowUpRight className="h-4 w-4 shrink-0 text-white/75" />
                        </div>
                        <p className="mt-2 text-xs text-white/80">{item.label}</p>
                      </div>
                    );
                  })}

                  {/* Dashed "+ Verifier Lab" Card (FINNOVA "+ Add item" style) */}
                  <Link
                    href={labHref}
                    className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-white/35 p-4 text-center transition-colors hover:border-white/70 hover:bg-white/10"
                  >
                    <Plus className="h-5 w-5 text-white/80" />
                    <span className="mt-1 text-xs font-medium text-white/90">
                      Test in Verifier Lab
                    </span>
                  </Link>
                </div>

                {selected.assumptions && selected.assumptions.length > 0 && (
                  <div className="mt-4 rounded-2xl bg-black/15 px-4 py-3 text-xs text-white/85">
                    <span className="font-semibold">Rule basis: </span>
                    {selected.assumptions.join(" · ")}
                  </div>
                )}
              </div>

              {/* Bottom Summary & White Pill CTA */}
              <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-white/15 pt-4">
                <div className="flex items-center gap-6 text-xs">
                  <div>
                    <p className="text-white/65">Evidence</p>
                    <p className="mt-0.5 text-sm font-bold tabular-nums">
                      {selected.evidence?.length ?? 0} metrics
                    </p>
                  </div>
                  <div>
                    <p className="text-white/65">Rule key</p>
                    <p className="mt-0.5 font-mono text-xs">{selected.rule_key}</p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      if (typeof window !== "undefined") {
                        void navigator.clipboard?.writeText(window.location.href);
                        setCopiedId(true);
                        setTimeout(() => setCopiedId(false), 1800);
                      }
                    }}
                    title="Copy workspace link"
                    aria-label="Copy workspace link"
                    className="flex h-10 w-10 items-center justify-center rounded-full bg-white/15 text-white transition-colors hover:bg-white/25"
                  >
                    <Link2 className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => window.print()}
                    title="Print memo"
                    aria-label="Print memo"
                    className="flex h-10 w-10 items-center justify-center rounded-full bg-white/15 text-white transition-colors hover:bg-white/25"
                  >
                    <Printer className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={onApprove}
                    className="rounded-full bg-white px-5 py-2.5 text-xs font-semibold text-[#14142b] shadow-sm transition-transform hover:scale-[1.02]"
                  >
                    {copiedId ? "Link copied!" : t("ui.dashboard.approve_cta")}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
