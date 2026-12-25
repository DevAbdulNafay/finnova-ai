"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { BarChart3 } from "lucide-react";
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
import { monthLabel } from "@/lib/date";

interface ChartRow {
  month: string;
  revenue: number | null;
  cash: number | null;
}

export function AnalyticsView() {
  const { records } = useAuth();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [ws, setWs] = useState<WorkspaceView | null>(null);
  const [loading, setLoading] = useState(false);

  const activeRecord = useMemo(
    () => records.find((r) => r.workspaceId === selectedId) ?? records[0] ?? null,
    [records, selectedId],
  );

  useEffect(() => {
    if (!activeRecord) {
      void Promise.resolve().then(() => {
        setWs(null);
        setSelectedId(null);
        setLoading(false);
      });
      return;
    }
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) setLoading(true);
      return getWorkspace(activeRecord.workspaceId, activeRecord.accountantToken)
        .then((data) => {
          if (!cancelled) setWs(data);
        })
        .catch(() => {
          if (!cancelled) setWs(null);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    });
    return () => {
      cancelled = true;
    };
  }, [activeRecord]);

  const series = useMemo(() => {
    if (!ws) return [];
    const rows = ws.chart_series as unknown as ChartRow[];
    return rows.map((r) => ({
      month: monthLabel(r.month).slice(0, 3),
      revenue: r.revenue ?? 0,
      cash: r.cash ?? 0,
    }));
  }, [ws]);

  const metricsList = useMemo(() => {
    if (!ws) return [];
    return Object.values(ws.metrics).filter((m) => m.display);
  }, [ws]);

  return (
    <AppShell pageTitle="Financial Analytics" breadcrumb="Computed Metrics">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">
              Financial Analytics
            </h1>
            <p className="text-muted text-sm">
              Every ratio, margin, and trend comes directly from the deterministic Python engine.
            </p>
          </div>

          {records.length > 0 && (
            <select
              aria-label="Select workspace for analytics"
              value={activeRecord?.workspaceId ?? ""}
              onChange={(e) => setSelectedId(e.currentTarget.value)}
              className="border-line bg-surface rounded-xl border px-3.5 py-2 text-xs font-medium text-[#202126]"
            >
              {records.map((r) => (
                <option key={r.workspaceId} value={r.workspaceId}>
                  {r.businessName} ({r.periodLabel})
                </option>
              ))}
            </select>
          )}
        </div>

        {!activeRecord ? (
          <div className="border-line bg-surface rounded-3xl border p-12 text-center">
            <BarChart3 className="text-muted mx-auto h-8 w-8" />
            <p className="mt-3 text-sm font-semibold text-[#202126]">No analytics data yet</p>
            <p className="text-muted mt-1 text-xs">
              Generate a workspace in Financial Reports to inspect computed ratios and charts.
            </p>
            <Link
              href="/reports"
              className="mt-4 inline-block rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
            >
              Go to Financial Reports
            </Link>
          </div>
        ) : loading || !ws ? (
          <p className="text-muted text-sm">Loading computed analytics...</p>
        ) : (
          <>
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="border-line bg-surface rounded-3xl border p-5 shadow-2xs">
                <h2 className="mb-3 text-sm font-semibold text-[#202126]">Revenue Trend</h2>
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e6e4dd" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#686b78" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#686b78" }} />
                      <Tooltip />
                      <Bar dataKey="revenue" fill="#4b3f72" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="border-line bg-surface rounded-3xl border p-5 shadow-2xs">
                <h2 className="mb-3 text-sm font-semibold text-[#202126]">Cash Flow Overview</h2>
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e6e4dd" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#686b78" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#686b78" }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="cash"
                        stroke="#245c3e"
                        fill="#e5efe7"
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            <div className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
              <h2 className="mb-4 text-base font-semibold text-[#202126]">
                Computed Financial Ratios &amp; Metrics
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {metricsList.map((m) => (
                  <div key={m.key} className="border-line rounded-2xl border bg-[#f8f7f4] p-4">
                    <p className="text-muted text-[11px] font-medium">{m.label}</p>
                    <p className="mt-1.5 text-xl font-semibold tabular-nums text-[#202126]">
                      {m.display}
                    </p>
                    <p className="text-muted mt-1 text-[10px]">
                      {m.key} · {m.period_label}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
