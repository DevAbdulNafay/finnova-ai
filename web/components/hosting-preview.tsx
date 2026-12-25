"use client";

import { useState } from "react";
import { FileText, LockKeyhole } from "lucide-react";
import { AuthModal } from "@/components/auth/auth-modal";
import { useAuth } from "@/lib/auth-context";

/** An explicit account-only preview. No uploads or requests to a local API. */
export function HostingPreview() {
  const { user, loading, recordsLoading, syncError, records } = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <main className="bg-paper text-ink grid min-h-screen place-items-center px-5 py-12">
      <section className="bg-surface border-line w-full max-w-lg rounded-3xl border p-8 shadow-sm">
        <div className="flex items-center gap-3 font-semibold">
          <FileText aria-hidden className="bg-lavender h-10 w-10 rounded-xl p-2" />
          Client Translator
        </div>
        <h1 className="mt-10 text-3xl font-semibold tracking-tight">
          {user ? "Your account" : "Account preview"}
        </h1>
        <p className="text-muted mt-3 text-sm leading-6" role="status">
          {loading || recordsLoading ? "Connecting…" : user
            ? syncError ? "Cloud sync is unavailable." : `Signed in · ${records.length} saved ${records.length === 1 ? "report" : "reports"}`
            : "Sign in with your email to check your account and cloud sync."}
        </p>
        <button type="button" className="bg-dark text-on-dark mt-6 w-full rounded-xl p-3 font-medium"
          disabled={loading} onClick={() => setOpen(true)}>
          {user ? "Manage account" : "Sign in or create an account"}
        </button>
        <p className="text-muted border-line mt-8 flex gap-3 border-t pt-5 text-sm leading-6">
          <LockKeyhole aria-hidden className="mt-1 h-4 w-4 shrink-0" />
          Uploads, memos and chat are unavailable while the report service is being connected.
        </p>
      </section>
      <AuthModal open={open} onClose={() => setOpen(false)} />
    </main>
  );
}
