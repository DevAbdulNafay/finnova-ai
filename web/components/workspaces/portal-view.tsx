"use client";

import Link from "next/link";
import { ArrowUpRight, Globe, Lock } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/lib/auth-context";
import { getClientToken } from "@/lib/token";

export function PortalView() {
  const { records } = useAuth();
  const approved = records
    .map((r) => ({ ...r, clientToken: r.clientToken ?? getClientToken(r.workspaceId) }))
    .filter((r) => r.status === "approved" && r.clientToken);

  return (
    <AppShell pageTitle="Client Portal" breadcrumb="Approved Memos">
      <div className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 sm:px-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">Client Portal</h1>
          <p className="text-muted text-sm">
            Only accountant-approved memos are accessible here. Drafts remain locked until sign-off.
          </p>
        </div>

        {approved.length === 0 ? (
          <div className="border-line bg-surface rounded-3xl border p-12 text-center">
            <Lock className="text-muted mx-auto h-8 w-8" />
            <p className="mt-3 text-sm font-semibold text-[#202126]">
              No approved client portals yet
            </p>
            <p className="text-muted mt-1 text-xs">
              Approve a memo in Memo Studio or the Approvals queue to unlock its client portal.
            </p>
            <Link
              href="/approvals"
              className="mt-4 inline-block rounded-xl bg-[#202126] px-4 py-2 text-xs font-semibold text-white"
            >
              Go to Approvals
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {approved.map((rec) => (
              <Link
                key={rec.workspaceId}
                href={`/c/${rec.workspaceId}#t=${rec.clientToken}`}
                className="border-line bg-surface group flex flex-col justify-between rounded-3xl border p-5 shadow-2xs transition-shadow hover:shadow-md"
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#e5efe7] text-[#245c3e]">
                      <Globe className="h-4 w-4" />
                    </span>
                    <div>
                      <p className="text-sm font-semibold text-[#202126]">{rec.businessName}</p>
                      <p className="text-muted text-xs">{rec.periodLabel}</p>
                    </div>
                  </div>
                  <ArrowUpRight className="text-muted h-4 w-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </div>
                <p className="text-muted mt-4 text-xs">
                  Open read-only client memo, charts, and numbers-locked Q&amp;A chat.
                </p>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
