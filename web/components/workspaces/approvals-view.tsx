"use client";

import Link from "next/link";
import { ArrowRight, CheckCircle2, Clock, ShieldCheck } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/lib/auth-context";

export function ApprovalsView() {
  const { records } = useAuth();
  const pending = records.filter((r) => r.status === "draft");
  const approved = records.filter((r) => r.status === "approved");

  return (
    <AppShell pageTitle="Approvals" breadcrumb="Accountant Queue">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">
            Accountant Approval Queue
          </h1>
          <p className="text-muted text-sm">
            Nothing reaches the client portal until an accountant reviews and signs off.
          </p>
        </div>

        <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-[#202126]">
            <Clock className="h-4 w-4 text-[#9a5226]" />
            Pending Review ({pending.length})
          </h2>

          {pending.length === 0 ? (
            <p className="text-muted text-xs">No memos awaiting approval right now.</p>
          ) : (
            <div className="space-y-3">
              {pending.map((rec) => (
                <div
                  key={rec.workspaceId}
                  className="border-line flex flex-wrap items-center justify-between gap-4 rounded-2xl border bg-[#f8e8df]/40 px-5 py-4"
                >
                  <div>
                    <p className="text-sm font-semibold text-[#202126]">{rec.businessName}</p>
                    <p className="text-muted text-xs">
                      {rec.periodLabel} · {rec.findingsCount} findings ({rec.highFindingsCount}{" "}
                      high) · {rec.headlineMetricLabel}: {rec.headlineMetricValue}
                    </p>
                  </div>
                  <Link
                    href={`/w/${rec.workspaceId}/review${
                      rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                    }`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
                  >
                    Review &amp; Approve <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-[#202126]">
            <ShieldCheck className="h-4 w-4 text-[#245c3e]" />
            Approved &amp; Released ({approved.length})
          </h2>
          {approved.length === 0 ? (
            <p className="text-muted text-xs">No memos have been approved yet.</p>
          ) : (
            <div className="space-y-2.5">
              {approved.map((rec) => (
                <div
                  key={rec.workspaceId}
                  className="border-line flex flex-wrap items-center justify-between gap-4 rounded-2xl border bg-[#e5efe7]/40 px-5 py-3.5"
                >
                  <div className="flex items-center gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-[#245c3e]" />
                    <div>
                      <p className="text-sm font-semibold text-[#202126]">{rec.businessName}</p>
                      <p className="text-muted text-xs">{rec.periodLabel}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {rec.clientToken && (
                      <Link
                        href={`/c/${rec.workspaceId}#t=${rec.clientToken}`}
                        className="border-line bg-surface rounded-xl border px-3 py-1.5 text-xs font-medium text-[#202126]"
                      >
                        Client Portal
                      </Link>
                    )}
                    <Link
                      href={`/w/${rec.workspaceId}/review${
                        rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                      }`}
                      className="text-xs font-semibold text-[#34547a] hover:underline"
                    >
                      View Memo
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
