"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Cloud, Cpu, Lock, ShieldCheck } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { getHealth, type Health } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export function SettingsView() {
  const { user, isConfigured, records, syncError } = useAuth();
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <AppShell pageTitle="Settings" breadcrumb="System & Account">
      <div className="mx-auto max-w-[1100px] space-y-6 px-4 py-6 sm:px-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#202126]">Settings</h1>
          <p className="text-muted text-sm">
            Account sync, calculation &amp; LLM engine status, and data privacy guarantees.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
            <div className="flex items-center gap-2.5">
              <Cloud className="h-5 w-5 text-[#4b3f72]" />
              <h2 className="text-base font-semibold text-[#202126]">Firebase Account Sync</h2>
            </div>
            <div className="mt-4 space-y-2 text-xs">
              <p className="text-muted">
                Configuration:{" "}
                <strong className="text-[#202126]">
                  {isConfigured ? "Connected" : "Local fallback (add NEXT_PUBLIC_FIREBASE_* keys)"}
                </strong>
              </p>
              <p className="text-muted">
                Signed-in user:{" "}
                <strong className="text-[#202126]">{user?.email ?? "Guest session"}</strong>
              </p>
              <p className="text-muted">
                Saved workspace records: <strong className="text-[#202126]">{records.length}</strong>
              </p>
              {syncError && (
                <p className="rounded-xl bg-[#f8e8df] px-3 py-2 text-xs text-[#8c4a2f]">
                  {syncError}
                </p>
              )}
            </div>
          </section>

          <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
            <div className="flex items-center gap-2.5">
              <Cpu className="h-5 w-5 text-[#34547a]" />
              <h2 className="text-base font-semibold text-[#202126]">Engine &amp; Models</h2>
            </div>
            {health ? (
              <div className="mt-4 space-y-2 text-xs">
                <p className="text-muted">
                  API Status: <strong className="text-[#245c3e]">{health.status}</strong>
                </p>
                <p className="text-muted">
                  Narration Model: <strong className="text-[#202126]">{health.narration_model}</strong>
                </p>
                <p className="text-muted">
                  Chat Model: <strong className="text-[#202126]">{health.chat_model}</strong>
                </p>
                <p className="text-muted">
                  Number Mode: <strong className="text-[#202126]">{health.number_mode}</strong>
                </p>
              </div>
            ) : (
              <p className="text-muted mt-4 text-xs">Unable to reach FastAPI health endpoint.</p>
            )}
          </section>
        </div>

        <section className="border-line bg-surface rounded-3xl border p-6 shadow-2xs">
          <div className="flex items-center gap-2.5">
            <Lock className="h-5 w-5 text-[#245c3e]" />
            <h2 className="text-base font-semibold text-[#202126]">
              Privacy &amp; Verification Architecture
            </h2>
          </div>
          <p className="text-muted mt-3 text-xs leading-relaxed">
            Uploaded CSV/Excel files are parsed in memory and immediately discarded — raw ledger
            rows and account labels are never stored in the database or sent to the language model.
            Only computed metrics, findings, monthly totals, memos, approvals, and chat messages are
            persisted.
          </p>
          <div className="mt-4">
            <Link
              href="/how-it-works"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#34547a] hover:underline"
            >
              <ShieldCheck className="h-4 w-4" />
              Read full architecture &amp; limitations →
            </Link>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
