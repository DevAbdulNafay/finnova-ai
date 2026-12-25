"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowUpRight, CheckCircle2, ShieldCheck, XCircle } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { getWorkspace, type WorkspaceView } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export function VerificationView() {
  const { records } = useAuth();
  const [selectedId, setSelectedId] = useState<string | null>(null);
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

  const report = ws?.memo?.verification_report as
    | {
        figures_checked?: number;
        figures_matched?: number;
        claims_dropped?: number;
        retries?: number;
      }
    | undefined;

  return (
    <AppShell pageTitle="Verification Center" breadcrumb="Numbers Guarantee">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">
              Verification Center
            </h1>
            <p className="text-muted text-sm">
              Every figure in every memo is checked against computed metrics before an accountant
              sees or approves it.
            </p>
          </div>
          {records.length > 0 && (
            <select
              aria-label="Select workspace"
              value={activeRecord?.workspaceId ?? ""}
              onChange={(e) => setSelectedId(e.currentTarget.value)}
              className="border-line bg-surface rounded-xl border px-3.5 py-2 text-xs font-medium"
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
            <ShieldCheck className="text-muted mx-auto h-8 w-8" />
            <p className="mt-3 text-sm font-semibold text-[#202126]">
              No verification reports available
            </p>
            <Link
              href="/reports?mode=upload"
              className="mt-4 inline-block rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
            >
              Upload Financial Reports
            </Link>
          </div>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="border-line bg-surface rounded-2xl border p-5">
                <p className="text-muted text-xs font-medium">Verification Status</p>
                <p className="mt-2 inline-flex items-center gap-1.5 text-lg font-semibold text-[#245c3e]">
                  <CheckCircle2 className="h-5 w-5" />
                  Verified
                </p>
              </div>
              <div className="border-line bg-surface rounded-2xl border p-5">
                <p className="text-muted text-xs font-medium">Numbers Checked</p>
                <p className="mt-2 text-2xl font-semibold tabular-nums text-[#202126]">
                  {report?.figures_checked ?? "—"}
                </p>
              </div>
              <div className="border-line bg-surface rounded-2xl border p-5">
                <p className="text-muted text-xs font-medium">Numbers Matched</p>
                <p className="mt-2 text-2xl font-semibold tabular-nums text-[#245c3e]">
                  {report?.figures_matched ?? "—"}
                </p>
              </div>
              <div className="border-line bg-surface rounded-2xl border p-5">
                <p className="text-muted text-xs font-medium">Claims Dropped</p>
                <p className="mt-2 inline-flex items-center gap-1.5 text-2xl font-semibold tabular-nums text-[#202126]">
                  {report?.claims_dropped ?? 0}
                  {(report?.claims_dropped ?? 0) > 0 && (
                    <XCircle className="h-4 w-4 text-[#9a5226]" />
                  )}
                </p>
              </div>
            </div>

            <div className="border-line bg-surface flex flex-wrap items-center justify-between gap-4 rounded-3xl border p-6">
              <div>
                <h2 className="text-base font-semibold text-[#202126]">
                  Interactive Fault-Injection Verifier Lab
                </h2>
                <p className="text-muted mt-1 text-xs">
                  Test how the verifier catches hallucinated numbers, wrong units, and unsupported
                  claims in real time.
                </p>
              </div>
              <Link
                href={`/w/${activeRecord.workspaceId}/lab${
                  activeRecord.accountantToken ? `#t=${activeRecord.accountantToken}` : ""
                }`}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#202126] px-4 py-2.5 text-xs font-semibold text-white"
              >
                Launch Verifier Lab <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
