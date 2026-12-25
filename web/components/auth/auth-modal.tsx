"use client";

import { useState, type FormEvent } from "react";
import { AlertTriangle, CheckCircle2, Cloud, Lock, LogOut, Mail, ShieldCheck, User as UserIcon, X } from "lucide-react";

import { useAuth } from "@/lib/auth-context";

export function AuthModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  // Unmount the form on close so credentials cannot reappear after sign-out.
  return open ? <AccountDialog onClose={onClose} /> : null;
}

function AccountDialog({ onClose }: { onClose: () => void }) {
  const {
    user,
    isConfigured,
    records,
    syncError,
    signInWithEmail,
    signUpWithEmail,
    signInWithGoogle,
    signOut,
    refreshRecords,
  } = useAuth();

  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "signin") {
        await signInWithEmail(email.trim(), password);
      } else {
        await signUpWithEmail(email.trim(), password, name);
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleGoogle() {
    setError(null);
    setBusy(true);
    try {
      await signInWithGoogle();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-[#14142b]/50 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Account & Cloud Sync"
    >
      <div className="bg-surface border-line relative my-auto w-full max-w-md rounded-3xl border shadow-2xl overflow-hidden">
        {/* Top FINNOVA-style dark header */}
        <div className="bg-[#1c1d22] text-[#f8f7f4] flex items-center justify-between px-6 py-5">
          <div className="flex items-center gap-3">
            <span className="bg-[#e9e5f4] text-[#4b3f72] flex h-10 w-10 items-center justify-center rounded-2xl">
              <ShieldCheck className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-semibold">
                {user ? "Account & Cloud Records" : "Sign in to Client Translator"}
              </h2>
              <p className="text-on-dark/60 text-xs">
                {user ? "Synced with Firebase Firestore" : "Save memos & records to your account"}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="bg-dark-2 text-on-dark/70 hover:text-on-dark flex h-8 w-8 items-center justify-center rounded-full"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-6">
          {user ? (
            <div className="space-y-5">
              <div className="bg-surface-2 flex items-center gap-3.5 rounded-2xl p-4">
                <div className="bg-accent text-on-accent flex h-12 w-12 shrink-0 items-center justify-center rounded-full text-lg font-semibold">
                  {(user.displayName ?? user.email ?? "U").slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-ink truncate font-semibold">
                    {user.displayName || "Accountant"}
                  </p>
                  <p className="text-muted truncate text-xs">{user.email}</p>
                </div>
                {syncError ? (
                  <span className="bg-caution-soft text-caution inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium">
                    <AlertTriangle className="h-3.5 w-3.5" /> Local only
                  </span>
                ) : (
                  <span className="bg-verified-soft text-verified inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Synced
                  </span>
                )}
              </div>

              {syncError && (
                <div className="bg-caution-soft text-caution rounded-2xl p-3 text-xs leading-relaxed">
                  <p>{syncError}</p>
                  <button
                    type="button"
                    onClick={() => void refreshRecords()}
                    className="mt-2 font-semibold underline"
                  >
                    Retry cloud sync
                  </button>
                </div>
              )}

              <div className="border-line flex items-center justify-between rounded-2xl border px-4 py-3">
                <div className="flex items-center gap-2.5 text-sm">
                  <Cloud className="text-accent h-4 w-4" />
                  <span className="text-ink font-medium">Saved financial memos</span>
                </div>
                <span className="bg-dark text-on-dark rounded-full px-3 py-0.5 text-xs font-semibold">
                  {records.length}
                </span>
              </div>

              <button
                type="button"
                onClick={async () => {
                  await signOut();
                  onClose();
                }}
                className="border-line text-danger hover:bg-danger-soft flex w-full items-center justify-center gap-2 rounded-full border py-2.5 text-sm font-medium transition-colors"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {!isConfigured && (
                <div className="bg-caution-soft text-caution rounded-2xl p-3.5 text-xs leading-relaxed">
                  <strong>Firebase keys not detected in .env.local.</strong> Your memos are currently
                  saved locally in this browser. Add{" "}
                  <code className="font-mono">NEXT_PUBLIC_FIREBASE_*</code> to{" "}
                  <code className="font-mono">web/.env.local</code> to enable cloud auth &amp;
                  Firestore sync.
                </div>
              )}

              <div className="bg-surface-2 flex rounded-full p-1">
                <button
                  type="button"
                  onClick={() => {
                    setMode("signin");
                    setError(null);
                  }}
                  className={`flex-1 rounded-full py-2 text-xs font-medium transition-colors ${
                    mode === "signin" ? "bg-accent text-on-accent shadow-sm" : "text-muted"
                  }`}
                >
                  Sign in
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("signup");
                    setError(null);
                  }}
                  className={`flex-1 rounded-full py-2 text-xs font-medium transition-colors ${
                    mode === "signup" ? "bg-accent text-on-accent shadow-sm" : "text-muted"
                  }`}
                >
                  Create account
                </button>
              </div>

              <form onSubmit={handleSubmit} className="space-y-3">
                {mode === "signup" && (
                  <label className="block">
                    <span className="text-muted mb-1 block text-xs font-medium">Full name</span>
                    <div className="border-line bg-surface-2 flex items-center gap-2 rounded-xl border px-3 py-2.5">
                      <UserIcon className="text-muted h-4 w-4" />
                      <input
                        type="text"
                        value={name}
                        onChange={(e) => setName(e.currentTarget.value)}
                        placeholder="Alex Morgan"
                        className="text-ink w-full bg-transparent text-sm outline-none"
                      />
                    </div>
                  </label>
                )}

                <label className="block">
                  <span className="text-muted mb-1 block text-xs font-medium">Email address</span>
                  <div className="border-line bg-surface-2 flex items-center gap-2 rounded-xl border px-3 py-2.5">
                    <Mail className="text-muted h-4 w-4" />
                    <input
                      type="email"
                      autoComplete="username"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.currentTarget.value)}
                      placeholder="you@firm.com"
                      className="text-ink w-full bg-transparent text-sm outline-none"
                    />
                  </div>
                </label>

                <label className="block">
                  <span className="text-muted mb-1 block text-xs font-medium">Password</span>
                  <div className="border-line bg-surface-2 flex items-center gap-2 rounded-xl border px-3 py-2.5">
                    <Lock className="text-muted h-4 w-4" />
                    <input
                      type="password"
                      autoComplete={mode === "signup" ? "new-password" : "current-password"}
                      required
                      minLength={6}
                      value={password}
                      onChange={(e) => setPassword(e.currentTarget.value)}
                      placeholder="••••••••"
                      className="text-ink w-full bg-transparent text-sm outline-none"
                    />
                  </div>
                </label>

                {error && <p className="text-danger text-xs">{error}</p>}

                <button
                  type="submit"
                  disabled={busy || !isConfigured}
                  className="bg-[#202126] text-white hover:bg-[#32343c] w-full rounded-xl py-2.5 text-sm font-medium shadow-sm transition-opacity disabled:opacity-50"
                >
                  {busy
                    ? "Please wait..."
                    : mode === "signin"
                      ? "Sign in with Email"
                      : "Create Account"}
                </button>
              </form>

              {process.env.NEXT_PUBLIC_FIREBASE_GOOGLE_SIGN_IN === "1" && (
                <button
                  type="button"
                  onClick={handleGoogle}
                  disabled={busy || !isConfigured}
                  className="border-line bg-surface text-ink hover:bg-surface-2 flex w-full items-center justify-center gap-2 rounded-full border py-2.5 text-sm font-medium transition-colors disabled:opacity-50"
                >
                  Continue with Google
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
