"use client";

import Link from "next/link";
import { ArrowUpRight, FileText } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/lib/auth-context";

export default function MemoHubPage() {
  const { records } = useAuth();

  return (
    <AppShell pageTitle="Memo Studio" breadcrumb="Select Workspace">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">Memo Studio</h1>
          <p className="text-muted text-sm">
            Select a client workspace to review, edit, re-verify, and approve its financial memo.
          </p>
        </div>

        {records.length === 0 ? (
          <div className="border-line bg-surface rounded-3xl border p-12 text-center">
            <FileText className="text-muted mx-auto h-8 w-8" />
            <p className="mt-3 text-sm font-semibold text-[#202126]">No memos created yet</p>
            <Link
              href="/reports"
              className="mt-4 inline-block rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
            >
              Create First Memo
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {records.map((rec) => (
              <Link
                key={rec.workspaceId}
                href={`/w/${rec.workspaceId}/review${
                  rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                }`}
                className="border-line bg-surface group flex flex-col justify-between rounded-3xl border p-5 shadow-2xs transition-shadow hover:shadow-md"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-base font-semibold text-[#202126]">{rec.businessName}</p>
                    <p className="text-muted text-xs">{rec.periodLabel}</p>
                  </div>
                  <ArrowUpRight className="text-muted h-4 w-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </div>
                <div className="mt-5 flex items-center justify-between">
                  <span className="text-lg font-semibold tabular-nums text-[#202126]">
                    {rec.headlineMetricValue}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                      rec.status === "approved"
                        ? "bg-[#e5efe7] text-[#245c3e]"
                        : "bg-[#f8e8df] text-[#8c4a2f]"
                    }`}
                  >
                    {rec.status === "approved" ? "Approved" : "Needs Review"}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
