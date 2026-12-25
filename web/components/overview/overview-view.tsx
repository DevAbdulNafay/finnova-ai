"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  FileSpreadsheet,
  FileText,
  Plus,
  ShieldCheck,
  Sparkles,
  Upload,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { AppShell } from "@/components/app-shell";
import { getWorkspace, type WorkspaceView } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useCopy } from "@/lib/copy";
import { monthLabel } from "@/lib/date";

interface ChartMonthRow {
  month: string;
  revenue: number | null;
  expenses?: number | null;
  net_profit?: number | null;
  cash: number | null;
}

function computeGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function OverviewView() {
  const { raw } = useCopy();
  const { user, records } = useAuth();

  const [greeting, setGreeting] = useState("Welcome back");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeWs, setActiveWs] = useState<WorkspaceView | null>(null);
  const [wsLoading, setWsLoading] = useState(false);

  useEffect(() => {
    void Promise.resolve().then(() => setGreeting(computeGreeting()));
  }, []);

  const activeRecord = useMemo(() => {
    if (records.length === 0) return null;
    return records.find((r) => r.workspaceId === selectedId) ?? records[0];
  }, [records, selectedId]);

  useEffect(() => {
    if (!activeRecord) {
      void Promise.resolve().then(() => {
        setActiveWs(null);
        setSelectedId(null);
        setWsLoading(false);
      });
      return;
    }
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) setWsLoading(true);
      return getWorkspace(activeRecord.workspaceId, activeRecord.accountantToken)
        .then((ws) => {
          if (!cancelled) setActiveWs(ws);
        })
        .catch(() => {
          if (!cancelled) setActiveWs(null);
        })
        .finally(() => {
          if (!cancelled) setWsLoading(false);
        });
    });
    return () => {
      cancelled = true;
    };
  }, [activeRecord]);

  const totalClients = useMemo(
    () => new Set(records.map((r) => r.businessName.trim().toLowerCase())).size,
    [records],
  );
  const reportsProcessed = records.length;
  const awaitingApproval = records.filter((r) => r.status === "draft").length;
  const verifiedReports = records.filter((r) => r.status === "approved").length;

  const chartData = useMemo(() => {
    if (!activeWs) return [];
    const rows = activeWs.chart_series as unknown as ChartMonthRow[];
    return rows.map((row) => ({
      month: monthLabel(row.month).slice(0, 3),
      revenue: row.revenue ?? 0,
      expenses: row.expenses ?? null,
      net_profit: row.net_profit ?? null,
      cash: row.cash ?? 0,
    }));
  }, [activeWs]);

  const findings = useMemo(() => {
    if (!activeWs) return [];
    return activeWs.findings as Array<{
      id: string;
      rule_key: string;
      severity: string;
      evidence?: string[];
    }>;
  }, [activeWs]);

  const ruleTitle = (ruleKey: string) => {
    const label = raw(`rule_labels.${ruleKey}`);
    return typeof label === "string" ? label : ruleKey;
  };

  const pipelineStages = [
    { label: "Uploaded", count: reportsProcessed, accent: "bg-[#e4ebf5] text-[#34547a]" },
    { label: "Calculated", count: reportsProcessed, accent: "bg-[#e9e5f4] text-[#4b3f72]" },
    {
      label: "Findings Detected",
      count: records.filter((r) => r.findingsCount > 0).length,
      accent: "bg-[#f8e8df] text-[#8c4a2f]",
    },
    { label: "AI Memo Generated", count: reportsProcessed, accent: "bg-[#e9e5f4] text-[#4b3f72]" },
    { label: "Numbers Verified", count: reportsProcessed, accent: "bg-[#e5efe7] text-[#245c3e]" },
    { label: "Accountant Approved", count: verifiedReports, accent: "bg-[#202126] text-white" },
  ];

  const accountantName = user?.displayName?.split(" ")[0] || "Accountant";

  return (
    <AppShell pageTitle="Overview" breadcrumb="Workspace">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        {/* Welcome Section */}
        <section className="border-line bg-surface flex flex-col justify-between gap-5 rounded-3xl border p-6 shadow-2xs lg:flex-row lg:items-center">
          <div>
            <p className="text-muted text-xs font-semibold uppercase tracking-wider">
              Financial Intelligence Workspace
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#202126] sm:text-3xl">
              {greeting}, {accountantName}.
            </h1>
            <p className="text-muted mt-1.5 max-w-2xl text-sm">
              Here&apos;s your financial intelligence workspace. Review client performance, verify
              insights, and manage financial reports.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/clients"
              className="border-line bg-surface inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold text-[#202126] transition-colors hover:bg-[#f2f1ec]"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Client
            </Link>
            <Link
              href="/reports?mode=upload"
              className="border-line bg-[#e9e5f4] inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold text-[#4b3f72] transition-colors hover:opacity-90"
            >
              <Upload className="h-3.5 w-3.5" />
              Upload Financial Report
            </Link>
            <Link
              href="/reports?mode=demo"
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-[#32343c]"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Generate Financial Memo
            </Link>
          </div>
        </section>

        {/* Top 4 Analytics Cards */}
        <section aria-label="Workspace metrics" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs">
            <div className="flex items-start justify-between">
              <p className="text-muted text-xs font-medium">Total Clients</p>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#e4ebf5] text-[#34547a]">
                <Users className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-3xl font-semibold tracking-tight tabular-nums text-[#202126]">
              {totalClients}
            </p>
            <p className="text-muted mt-1 text-xs">Active businesses in your practice</p>
          </div>

          <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs">
            <div className="flex items-start justify-between">
              <p className="text-muted text-xs font-medium">Reports Processed</p>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#e9e5f4] text-[#4b3f72]">
                <FileSpreadsheet className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-3xl font-semibold tracking-tight tabular-nums text-[#202126]">
              {reportsProcessed}
            </p>
            <p className="text-muted mt-1 text-xs">P&amp;L and balance sheet packages</p>
          </div>

          <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs">
            <div className="flex items-start justify-between">
              <p className="text-muted text-xs font-medium">Memos Awaiting Approval</p>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#f8e8df] text-[#8c4a2f]">
                <Clock className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-3xl font-semibold tracking-tight tabular-nums text-[#202126]">
              {awaitingApproval}
            </p>
            <p className="text-muted mt-1 text-xs">Pending accountant sign-off</p>
          </div>

          <div className="border-line bg-surface rounded-2xl border p-5 shadow-2xs">
            <div className="flex items-start justify-between">
              <p className="text-muted text-xs font-medium">Verified Reports</p>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#e5efe7] text-[#245c3e]">
                <ShieldCheck className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-3xl font-semibold tracking-tight tabular-nums text-[#202126]">
              {verifiedReports}
            </p>
            <p className="text-muted mt-1 text-xs">Approved and shared with clients</p>
          </div>
        </section>

        {/* AI Processing Pipeline */}
        <section className="border-line bg-surface rounded-3xl border p-5 shadow-2xs">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[#202126]">AI Processing Pipeline</h2>
              <p className="text-muted text-xs">
                Deterministic calculation, numbers-locked narration, and human approval stages
              </p>
            </div>
            <Link
              href="/verification"
              className="text-xs font-medium text-[#34547a] hover:underline"
            >
              Open Verification Center →
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {pipelineStages.map((stage, index) => (
              <div
                key={stage.label}
                className="border-line bg-[#f8f7f4] relative flex flex-col justify-between rounded-2xl border p-3.5"
              >
                <div className="flex items-center justify-between">
                  <span className="text-muted text-[10px] font-semibold uppercase">
                    Step {index + 1}
                  </span>
                  <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${stage.accent}`}>
                    {stage.count}
                  </span>
                </div>
                <p className="mt-2.5 text-xs font-semibold text-[#202126]">{stage.label}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Financial Performance */}
        <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-[#202126]">Financial Performance</h2>
                {activeRecord?.source === "demo" && (
                  <span className="rounded-full bg-[#f8e8df] px-2.5 py-0.5 text-[10px] font-semibold text-[#8c4a2f]">
                    Synthetic Demo Data
                  </span>
                )}
              </div>
              <p className="text-muted text-xs">
                {activeRecord
                  ? `Showing computed series for ${activeRecord.businessName} (${activeRecord.periodLabel})`
                  : "Upload a report or run a synthetic demo to visualize computed financial performance"}
              </p>
            </div>

            {records.length > 0 && (
              <div className="flex items-center gap-2">
                <select
                  aria-label="Select client workspace"
                  value={activeRecord?.workspaceId ?? ""}
                  onChange={(e) => setSelectedId(e.currentTarget.value)}
                  className="border-line bg-surface rounded-xl border px-3 py-1.5 text-xs font-medium text-[#202126]"
                >
                  {records.map((rec) => (
                    <option key={rec.workspaceId} value={rec.workspaceId}>
                      {rec.businessName} ({rec.periodLabel})
                    </option>
                  ))}
                </select>
                {activeRecord && (
                  <Link
                    href={`/analytics`}
                    className="border-line rounded-xl border px-3 py-1.5 text-xs font-medium text-[#202126] hover:bg-[#f2f1ec]"
                  >
                    Full Analytics
                  </Link>
                )}
              </div>
            )}
          </div>

          {!activeRecord ? (
            <div className="border-line flex flex-col items-center justify-center rounded-2xl border border-dashed bg-[#f8f7f4] px-6 py-12 text-center">
              <FileSpreadsheet className="text-muted h-8 w-8" />
              <p className="mt-3 text-sm font-semibold text-[#202126]">
                No financial reports loaded yet
              </p>
              <p className="text-muted mt-1 max-w-md text-xs">
                All charts and ratios come directly from the deterministic calculation engine.
                Upload a P&amp;L and Balance Sheet or launch a labeled synthetic demo business.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link
                  href="/reports?mode=upload"
                  className="rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
                >
                  Upload Reports
                </Link>
                <Link
                  href="/reports?mode=demo"
                  className="border-line bg-surface rounded-xl border px-4 py-2 text-xs font-semibold text-[#202126]"
                >
                  Try Synthetic Demo
                </Link>
              </div>
            </div>
          ) : wsLoading ? (
            <p className="text-muted py-10 text-center text-xs">Loading computed series...</p>
          ) : chartData.length === 0 ? (
            <p className="text-muted py-8 text-center text-xs">
              Monthly chart series unavailable for this workspace.
            </p>
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              {/* Revenue vs Expenses */}
              <div className="border-line rounded-2xl border bg-[#f8f7f4]/60 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <p className="text-xs font-semibold text-[#202126]">
                    Monthly Revenue Performance
                  </p>
                  <span className="rounded-full bg-[#e4ebf5] px-2 py-0.5 text-[10px] font-medium text-[#34547a]">
                    Computed
                  </span>
                </div>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e6e4dd" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#686b78" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#686b78" }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: 12,
                          border: "1px solid #e6e4dd",
                          fontSize: 12,
                        }}
                      />
                      <Bar dataKey="revenue" name="Revenue" fill="#4b3f72" radius={[6, 6, 0, 0]} />
                      {chartData.some((d) => d.expenses !== null) && (
                        <Bar
                          dataKey="expenses"
                          name="Expenses"
                          fill="#c9886b"
                          radius={[6, 6, 0, 0]}
                        />
                      )}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Cash Flow Overview */}
              <div className="border-line rounded-2xl border bg-[#f8f7f4]/60 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <p className="text-xs font-semibold text-[#202126]">Cash Balance Trend</p>
                  <span className="rounded-full bg-[#e5efe7] px-2 py-0.5 text-[10px] font-medium text-[#245c3e]">
                    Liquidity
                  </span>
                </div>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e6e4dd" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#686b78" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#686b78" }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: 12,
                          border: "1px solid #e6e4dd",
                          fontSize: 12,
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="cash"
                        name="Cash"
                        stroke="#245c3e"
                        strokeWidth={2}
                        fill="#e5efe7"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Bottom Grid: Recent Client Activity + Critical Findings & Pending Approvals */}
        <div className="grid gap-6 xl:grid-cols-[1.45fr_1fr]">
          {/* Recent Client Activity */}
          <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-[#202126]">Recent Client Activity</h2>
                <p className="text-muted text-xs">Latest processed reports and verification state</p>
              </div>
              <Link href="/clients" className="text-xs font-medium text-[#34547a] hover:underline">
                View all clients →
              </Link>
            </div>

            {records.length === 0 ? (
              <p className="text-muted py-6 text-xs">No client activity recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-line text-muted border-b">
                      <th className="pb-2.5 font-medium">Client</th>
                      <th className="pb-2.5 font-medium">Period</th>
                      <th className="pb-2.5 font-medium">Status</th>
                      <th className="pb-2.5 font-medium">Updated</th>
                      <th className="pb-2.5 text-right font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#e6e4dd]">
                    {records.slice(0, 6).map((rec) => (
                      <tr key={rec.workspaceId} className="hover:bg-[#f8f7f4]">
                        <td className="py-3 pr-3 font-medium text-[#202126]">
                          {rec.businessName}
                        </td>
                        <td className="text-muted py-3 pr-3">{rec.periodLabel}</td>
                        <td className="py-3 pr-3">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                              rec.status === "approved"
                                ? "bg-[#e5efe7] text-[#245c3e]"
                                : "bg-[#f8e8df] text-[#8c4a2f]"
                            }`}
                          >
                            {rec.status === "approved" ? (
                              <CheckCircle2 className="h-3 w-3" />
                            ) : (
                              <Clock className="h-3 w-3" />
                            )}
                            {rec.status === "approved" ? "Approved" : "Draft"}
                          </span>
                        </td>
                        <td className="text-muted py-3 pr-3">
                          {new Date(rec.updatedAt).toLocaleDateString()}
                        </td>
                        <td className="py-3 text-right">
                          <Link
                            href={`/w/${rec.workspaceId}/review${
                              rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                            }`}
                            className="inline-flex items-center gap-1 font-semibold text-[#202126] hover:underline"
                          >
                            Open <ArrowUpRight className="h-3.5 w-3.5" />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Right Column: Critical Findings + Pending Approvals */}
          <div className="space-y-6">
            {/* Critical Financial Findings */}
            <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold text-[#202126]">
                  Critical Financial Findings
                </h2>
                <Link
                  href="/insights"
                  className="text-xs font-medium text-[#34547a] hover:underline"
                >
                  All insights →
                </Link>
              </div>

              {findings.length === 0 ? (
                <p className="text-muted text-xs">
                  Select or generate a report to inspect detected financial findings.
                </p>
              ) : (
                <ul className="space-y-2.5">
                  {findings.slice(0, 4).map((f) => (
                    <li
                      key={f.id}
                      className="border-line flex items-center justify-between gap-3 rounded-2xl border bg-[#f8f7f4] px-3.5 py-2.5"
                    >
                      <div className="flex min-w-0 items-center gap-2.5">
                        <AlertTriangle
                          className={`h-4 w-4 shrink-0 ${
                            f.severity === "high"
                              ? "text-[#b43c3c]"
                              : f.severity === "medium"
                                ? "text-[#9a5226]"
                                : "text-[#245c3e]"
                          }`}
                        />
                        <span className="truncate text-xs font-medium text-[#202126]">
                          {ruleTitle(f.rule_key)}
                        </span>
                      </div>
                      {activeRecord && (
                        <Link
                          href={`/w/${activeRecord.workspaceId}/review${
                            activeRecord.accountantToken
                              ? `#t=${activeRecord.accountantToken}`
                              : ""
                          }`}
                          className="shrink-0 text-[11px] font-semibold text-[#34547a] hover:underline"
                        >
                          Inspect
                        </Link>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            {/* Pending Approvals */}
            <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold text-[#202126]">Pending Approvals</h2>
                <Link
                  href="/approvals"
                  className="text-xs font-medium text-[#34547a] hover:underline"
                >
                  Queue ({awaitingApproval}) →
                </Link>
              </div>

              {awaitingApproval === 0 ? (
                <p className="text-muted text-xs">
                  All generated memos have been reviewed and approved.
                </p>
              ) : (
                <ul className="space-y-2.5">
                  {records
                    .filter((r) => r.status === "draft")
                    .slice(0, 3)
                    .map((rec) => (
                      <li
                        key={rec.workspaceId}
                        className="border-line flex items-center justify-between gap-3 rounded-2xl border bg-[#f8e8df]/45 px-3.5 py-2.5"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-xs font-semibold text-[#202126]">
                            {rec.businessName}
                          </p>
                          <p className="text-muted text-[11px]">
                            {rec.findingsCount} findings · {rec.periodLabel}
                          </p>
                        </div>
                        <Link
                          href={`/w/${rec.workspaceId}/review${
                            rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                          }`}
                          className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-[#202126] px-3 py-1.5 text-[11px] font-semibold text-white"
                        >
                          <FileText className="h-3 w-3" />
                          Review Memo
                          <ArrowRight className="h-3 w-3" />
                        </Link>
                      </li>
                    ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
