"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { ArrowUpRight, Clock, FileText, FolderOpen } from "lucide-react";

import { ApiError, getDemos, getWorkspace, templateUrl, validateUpload, type DemoInfo, type ValidateResponse } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useCopy } from "@/lib/copy";
import { monthLabel } from "@/lib/date";
import { storeToken } from "@/lib/token";
import { streamGeneration } from "@/lib/stream";
import { ProgressPanel, type GenStep } from "./progress-panel";
import { ValidationPanel } from "./validation-panel";

type Mode = "demo" | "upload";
type Phase = "idle" | "generating" | "done" | "failed";

const CURRENCIES: { code: string; symbol: string }[] = [
  { code: "USD", symbol: "$" },
  { code: "EUR", symbol: "€" },
  { code: "GBP", symbol: "£" },
  { code: "PKR", symbol: "₨" },
  { code: "other", symbol: "" },
];

function inferBusinessName(filename: string): string {
  const stem = filename
    .replace(/\.(xlsx|xls|csv)$/i, "")
    .replace(/^(temp|sample)[_-]+/i, "")
    .replace(/[_-]+(financials|pnl|balance[_-]?sheet|report)$/i, "")
    .replace(/[_-]+/g, " ")
    .trim();
  if (!stem) return "";
  return stem.replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function SetupView() {
  const { t, loaded } = useCopy();
  const { records, saveDocumentRecord, user, loading: authLoading, isConfigured } = useAuth();
  const searchParams = useSearchParams();
  const rawUrlMode = searchParams.get("mode");
  const defaultMode: Mode = rawUrlMode === "upload" ? "upload" : "demo";
  const [modeOverride, setModeOverride] = useState<{ forUrl: string | null; value: Mode } | null>(
    null,
  );
  const mode: Mode =
    modeOverride && modeOverride.forUrl === rawUrlMode ? modeOverride.value : defaultMode;
  const setMode = (next: Mode) => setModeOverride({ forUrl: rawUrlMode, value: next });
  const [demos, setDemos] = useState<DemoInfo[] | null>(null);
  const [selectedDemo, setSelectedDemo] = useState<string | null>(null);

  const [workbook, setWorkbook] = useState<File | null>(null);
  const [pnl, setPnl] = useState<File | null>(null);
  const [bs, setBs] = useState<File | null>(null);
  const pnlInputRef = useRef<HTMLInputElement>(null);
  const bsInputRef = useRef<HTMLInputElement>(null);
  const wbInputRef = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  const [currencyCode, setCurrencyCode] = useState("USD");
  const [currencySymbol, setCurrencySymbol] = useState("$");
  const [segment, setSegment] = useState("generic");
  const [validation, setValidation] = useState<ValidateResponse | null>(null);
  const [validating, setValidating] = useState(false);
  const [validationError, setValidationError] = useState("");

  const [phase, setPhase] = useState<Phase>("idle");
  const [genStep, setGenStep] = useState<GenStep | "done" | null>(null);
  const [attempts, setAttempts] = useState(0);
  const [result, setResult] = useState<{ id: string; token: string | null } | null>(null);
  const [errorMsg, setErrorMsg] = useState("");
  const [copied, setCopied] = useState(false);
  const validateSeq = useRef(0);

  useEffect(() => {
    getDemos()
      .then(setDemos)
      .catch(() => setDemos([]));
  }, []);

  useEffect(() => {
    if (isConfigured && !authLoading && !user) {
      let cancelled = false;
      void Promise.resolve().then(() => {
        if (cancelled) return;
        setPhase("idle");
        setGenStep(null);
        setAttempts(0);
        setResult(null);
        setErrorMsg("");
        ++validateSeq.current;
        setValidating(false);
        setValidation(null);
        setValidationError("");
        setCopied(false);
      });
      return () => {
        cancelled = true;
      };
    }
  }, [isConfigured, authLoading, user]);

  async function runValidate(next: { workbook: File | null; pnl: File | null; bs: File | null }) {
    const seq = ++validateSeq.current;
    setValidation(null);
    setValidationError("");
    const ready = next.workbook !== null ? !next.pnl && !next.bs : !!next.pnl && !!next.bs;
    if (!ready) {
      setValidating(false);
      return;
    }
    setValidating(true);
    const form = new FormData();
    if (next.workbook) form.append("workbook", next.workbook);
    if (next.pnl) form.append("pnl", next.pnl);
    if (next.bs) form.append("balance_sheet", next.bs);
    try {
      const res = await validateUpload(form);
      if (seq === validateSeq.current) setValidation(res);
    } catch (error) {
      if (seq === validateSeq.current) {
        setValidationError(error instanceof ApiError && error.status === 413
          ? "The upload is too large. Reduce the combined file size and try again."
          : "We couldn't validate these files. Check your connection and select them again.");
      }
    } finally {
      if (seq === validateSeq.current) setValidating(false);
    }
  }

  const canGenerate =
    !authLoading && phase !== "generating" &&
    (mode === "demo"
      ? selectedDemo !== null
      : name.trim().length > 0 && validation?.ok === true);

  async function generate() {
    const form = new FormData();
    if (mode === "demo") {
      if (!selectedDemo) return;
      form.append("demo", selectedDemo);
    } else {
      form.append("name", name.trim());
      form.append("currency_code", currencyCode);
      form.append("currency_symbol", currencySymbol || "$");
      form.append("segment", segment);
      form.append("language", "en");
      if (workbook) form.append("workbook", workbook);
      if (pnl) form.append("pnl", pnl);
      if (bs) form.append("balance_sheet", bs);
    }

    setPhase("generating");
    setGenStep(null);
    setAttempts(0);
    setErrorMsg("");
    setResult(null);

    let sawTerminal = false;
    try {
      for await (const event of streamGeneration("/api/workspaces", { body: form })) {
        if (event.type === "step") {
          setGenStep(event.step);
          if (event.step === "verifying" && typeof event.attempts === "number") {
            setAttempts(event.attempts);
          }
        } else if (event.type === "done") {
          sawTerminal = true;
          setGenStep("done");
          if (event.workspace_id) {
            const token = event.accountant_token ?? null;
            if (token) storeToken(event.workspace_id, token);
            setResult({ id: event.workspace_id, token });
            const now = new Date().toISOString();
            const fallbackName =
              mode === "demo"
                ? demos?.find((d) => d.slug === selectedDemo)?.name ?? "Demo Business"
                : name.trim() || "New Business";
            // Fetch workspace summary to persist rich metadata to Firebase / local records
            void getWorkspace(event.workspace_id, token)
              .then((ws) => {
                const wsName =
                  typeof ws.context.name === "string" && ws.context.name
                    ? ws.context.name
                    : fallbackName;
                const series = ws.chart_series as Array<{ month?: string }>;
                const lastM = series.length > 0 ? series[series.length - 1]?.month : undefined;
                const metrics = Object.values(ws.metrics).filter((m) => m.display);
                const findings = ws.findings as Array<{ severity?: string }>;
                return saveDocumentRecord({
                  workspaceId: event.workspace_id!,
                  businessName: wsName,
                  periodLabel: lastM ? monthLabel(lastM) : "Current period",
                  status: ws.status === "approved" ? "approved" : "draft",
                  accountantToken: token,
                  clientToken: null,
                  findingsCount: findings.length,
                  highFindingsCount: findings.filter((f) => f.severity === "high").length,
                  headlineMetricLabel: metrics[0]?.label ?? "Headline",
                  headlineMetricValue: metrics[0]?.display ?? "—",
                  source: mode,
                  createdAt: now,
                  updatedAt: now,
                });
              })
              .catch(() =>
                saveDocumentRecord({
                  workspaceId: event.workspace_id!,
                  businessName: fallbackName,
                  periodLabel: "Current period",
                  status: "draft",
                  accountantToken: token,
                  clientToken: null,
                  findingsCount: 0,
                  highFindingsCount: 0,
                  headlineMetricLabel: "Memo",
                  headlineMetricValue: "Ready",
                  source: mode,
                  createdAt: now,
                  updatedAt: now,
                }),
              );
          }
          setPhase("done");
        } else if (event.type === "error") {
          sawTerminal = true;
          setErrorMsg(event.message || t("error_generic"));
          setPhase("failed");
        }
      }
      // The stream ended without a done/error event.
      if (!sawTerminal) {
        setErrorMsg(t("error_generic"));
        setPhase("failed");
      }
    } catch {
      setErrorMsg(t("error_generic"));
      setPhase("failed");
    }
  }

  const reviewHref = result
    ? `/w/${result.id}/review${result.token ? `#t=${result.token}` : ""}`
    : "#";
  const shareLink =
    result && typeof window !== "undefined"
      ? `${window.location.origin}${reviewHref}`
      : "";

  async function copyLink() {
    if (!shareLink) return;
    try {
      await navigator.clipboard.writeText(shareLink);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard may be blocked; the link is visible to copy by hand */
    }
  }

  if (!loaded) {
    return <p className="text-muted p-8 text-sm">{t("ui.loading")}</p>;
  }

  return (
    <div className="mx-auto max-w-[1280px] space-y-6 px-4 pt-5 pb-12">
      {/* FINNOVA-style Hub Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-ink text-2xl font-bold tracking-tight sm:text-3xl">
            {t("ui.setup.title")}
          </h1>
          <p className="text-muted mt-0.5 text-sm">
            {user
              ? `Signed in as ${user.displayName || user.email} · Records auto-save to your account`
              : isConfigured ? t("ui.setup.guest_note") : t("ui.setup.demo_intro")}
          </p>
        </div>
        <Link
          href="/documents"
          className="bg-surface border-line text-ink hover:border-accent flex h-10 items-center gap-2 rounded-full border px-4 text-xs font-semibold shadow-2xs transition-colors"
        >
          <FolderOpen className="text-accent h-4 w-4" />
          Saved Documents ({records.length})
        </Link>
      </div>

      {/* Recent Saved Documents Quick Strip */}
      {records.length > 0 && (
        <section aria-label="Recent documents" className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {records.slice(0, 3).map((rec, idx) => (
            <Link
              key={rec.workspaceId}
              href={`/w/${rec.workspaceId}/review${rec.accountantToken ? `#t=${rec.accountantToken}` : ""}`}
              className={`group flex flex-col justify-between rounded-3xl p-5 transition-all hover:shadow-md ${
                idx === 0
                  ? "bg-dark text-on-dark shadow-lg"
                  : "bg-surface border-line text-ink border shadow-sm"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span
                    className={`flex h-9 w-9 items-center justify-center rounded-full ${
                      idx === 0 ? "bg-accent text-white" : "bg-accent-soft text-accent"
                    }`}
                  >
                    <FileText className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold">{rec.businessName}</p>
                    <p className={`text-xs ${idx === 0 ? "text-white/60" : "text-muted"}`}>
                      {rec.periodLabel}
                    </p>
                  </div>
                </div>
                <ArrowUpRight
                  className={`h-4 w-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 ${
                    idx === 0 ? "text-white/70" : "text-muted"
                  }`}
                />
              </div>

              <div className="mt-4 flex items-center justify-between">
                <span className="text-xl font-bold tabular-nums">{rec.headlineMetricValue}</span>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    rec.status === "approved"
                      ? "bg-verified-soft text-verified"
                      : idx === 0
                        ? "bg-white/15 text-white"
                        : "bg-surface-2 text-muted"
                  }`}
                >
                  <Clock className="h-3 w-3" />
                  {rec.status === "approved" ? "Approved" : "Draft"}
                </span>
              </div>
            </Link>
          ))}
        </section>
      )}

      <div id="create-memo" className="bg-surface border-line rounded-3xl border p-6 shadow-sm sm:p-8">

      {phase === "done" && result ? (
        <section className="border-verified/40 bg-verified-soft mt-6 rounded-lg border p-5">
          <h2 className="text-verified flex items-center gap-2 font-semibold">
            <span aria-hidden>✓</span>
            {t("ui.setup.link_title")}
          </h2>
          <p className="text-ink mt-2 text-sm">{t("ui.setup.link_note")}</p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <input
              readOnly
              value={shareLink}
              className="border-line bg-surface text-muted flex-1 rounded-md border px-3 py-2 text-sm"
              onFocus={(event) => event.currentTarget.select()}
            />
            <button
              type="button"
              onClick={copyLink}
              className="border-line hover:bg-paper rounded-md border px-3 py-2 text-sm"
            >
              {copied ? t("ui.setup.copied") : t("ui.setup.copy_link")}
            </button>
          </div>
          <Link
            href={reviewHref}
            className="bg-teal mt-4 inline-block rounded-md px-4 py-2 text-sm font-medium text-on-accent"
          >
            {t("ui.setup.open_review")}
          </Link>
        </section>
      ) : phase === "generating" || phase === "failed" ? (
        <section className="border-line bg-surface mt-6 rounded-lg border p-5">
          <ProgressPanel current={genStep} attempts={attempts} totalAttempts={3} />
          {phase === "failed" && (
            <div className="mt-4">
              <p className="text-danger text-sm">{errorMsg || t("ui.setup.failed")}</p>
              <button
                type="button"
                onClick={generate}
                className="border-line hover:bg-paper mt-2 rounded-md border px-3 py-2 text-sm"
              >
                {t("ui.setup.retry")}
              </button>
            </div>
          )}
        </section>
      ) : (
        <>
          <div className="no-print mt-6 flex gap-2" role="tablist">
            <ModeTab active={mode === "demo"} onClick={() => setMode("demo")}>
              {t("ui.setup.choose_demo")}
            </ModeTab>
            <ModeTab active={mode === "upload"} onClick={() => setMode("upload")}>
              {t("ui.setup.upload")}
            </ModeTab>
          </div>

          {mode === "demo" ? (
            <div className="mt-5">
              <p className="text-muted text-sm">{t("ui.setup.demo_intro")}</p>
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                {(demos ?? []).map((demo) => (
                  <button
                    key={demo.slug}
                    type="button"
                    onClick={() => setSelectedDemo(demo.slug)}
                    aria-pressed={selectedDemo === demo.slug}
                    className={`rounded-lg border p-4 text-left ${
                      selectedDemo === demo.slug
                        ? "border-teal bg-teal-soft"
                        : "border-line bg-surface hover:border-teal/50"
                    }`}
                  >
                    <span className="text-ink block font-medium">{demo.name}</span>
                    <span className="text-muted mt-1 block text-sm">{demo.blurb}</span>
                    <span className="text-caution bg-caution-soft mt-2 inline-block rounded px-1.5 py-0.5 text-xs">
                      {t("ui.setup.synthetic_tag")}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mt-5 space-y-5">
              <div className="border-line bg-surface rounded-lg border p-4">
                <p className="text-muted text-sm">{t("ui.setup.upload_hint")}</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <FileField
                    label="P&L (.csv)"
                    accept=".csv,text/csv"
                    inputRef={pnlInputRef}
                    onChange={(file) => {
                      setPnl(file);
                      let nextWorkbook = workbook;
                      if (file && workbook) {
                        nextWorkbook = null;
                        setWorkbook(null);
                        if (wbInputRef.current) wbInputRef.current.value = "";
                      }
                      if (file && !name.trim()) {
                        const inferred = inferBusinessName(file.name);
                        if (inferred) setName(inferred);
                      }
                      void runValidate({ workbook: nextWorkbook, pnl: file, bs });
                    }}
                  />
                  <FileField
                    label="Balance Sheet (.csv)"
                    accept=".csv,text/csv"
                    inputRef={bsInputRef}
                    onChange={(file) => {
                      setBs(file);
                      let nextWorkbook = workbook;
                      if (file && workbook) {
                        nextWorkbook = null;
                        setWorkbook(null);
                        if (wbInputRef.current) wbInputRef.current.value = "";
                      }
                      if (file && !name.trim()) {
                        const inferred = inferBusinessName(file.name);
                        if (inferred) setName(inferred);
                      }
                      void runValidate({ workbook: nextWorkbook, pnl, bs: file });
                    }}
                  />
                  <FileField
                    label="Workbook (.xlsx)"
                    accept=".xlsx,.xls,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    inputRef={wbInputRef}
                    onChange={(file) => {
                      setWorkbook(file);
                      let nextPnl = pnl;
                      let nextBs = bs;
                      if (file && (pnl || bs)) {
                        nextPnl = null;
                        nextBs = null;
                        setPnl(null);
                        setBs(null);
                        if (pnlInputRef.current) pnlInputRef.current.value = "";
                        if (bsInputRef.current) bsInputRef.current.value = "";
                      }
                      if (file && !name.trim()) {
                        const inferred = inferBusinessName(file.name);
                        if (inferred) setName(inferred);
                      }
                      void runValidate({ workbook: file, pnl: nextPnl, bs: nextBs });
                    }}
                  />
                </div>
                <a
                  href={templateUrl()}
                  className="text-teal mt-3 inline-block text-sm underline"
                >
                  {t("ui.setup.template_link")}
                </a>
              </div>

              <ContextForm
                name={name}
                setName={setName}
                currencyCode={currencyCode}
                currencySymbol={currencySymbol}
                setCurrency={(code) => {
                  setCurrencyCode(code);
                  const found = CURRENCIES.find((c) => c.code === code);
                  if (found && found.symbol) setCurrencySymbol(found.symbol);
                }}
                setCurrencySymbol={setCurrencySymbol}
                segment={segment}
                setSegment={setSegment}
              />

              {workbook && (pnl || bs) && <p role="alert">{t("ui.setup.upload_hint")}</p>}
              {validating && <p className="text-muted text-sm">{t("ui.loading")}</p>}
              {validationError && <p className="text-danger text-sm" role="alert">{validationError}</p>}
              {validation && (
                <div className="space-y-4">
                  <ValidationPanel report={validation.report as { issues?: [] }} />
                  {validation.preview.length > 0 && <PreviewTable preview={validation.preview} />}
                </div>
              )}
              {validation?.ok && !name.trim() && (
                <p className="text-caution text-sm" role="status">
                  Enter a business name above to enable memo generation.
                </p>
              )}
            </div>
          )}

          <button
            type="button"
            onClick={generate}
            disabled={!canGenerate}
            className="bg-accent text-on-accent hover:bg-accent/90 mt-6 rounded-full px-6 py-3 text-sm font-semibold shadow-sm transition-colors disabled:cursor-not-allowed disabled:opacity-40"
          >
            {t("ui.setup.generate")}
          </button>
        </>
      )}
      </div>
    </div>
  );
}

function ModeTab({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`rounded-md px-4 py-2 text-sm font-medium ${
        active ? "bg-ink text-paper" : "border-line bg-surface text-muted border"
      }`}
    >
      {children}
    </button>
  );
}

function FileField({
  label,
  accept,
  inputRef,
  onChange,
}: {
  label: string;
  accept?: string;
  inputRef?: React.RefObject<HTMLInputElement | null>;
  onChange: (file: File | null) => void;
}) {
  return (
    <label className="text-sm">
      <span className="text-muted block">{label}</span>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="mt-1 block w-full text-sm"
        onChange={(event) => onChange(event.currentTarget.files?.[0] ?? null)}
      />
    </label>
  );
}

function ContextForm(props: {
  name: string;
  setName: (v: string) => void;
  currencyCode: string;
  currencySymbol: string;
  setCurrency: (code: string) => void;
  setCurrencySymbol: (v: string) => void;
  segment: string;
  setSegment: (v: string) => void;
}) {
  const { t } = useCopy();
  return (
    <div className="border-line bg-surface rounded-lg border p-4">
      <h2 className="font-medium">{t("ui.setup.context_title")}</h2>
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        <label className="text-sm">
          <span className="text-muted block">{t("ui.setup.name_label")}</span>
          <input
            type="text"
            value={props.name}
            placeholder={t("ui.setup.name_placeholder")}
            onChange={(event) => props.setName(event.currentTarget.value)}
            className="border-line mt-1 w-full rounded-md border px-3 py-2"
          />
        </label>
        <label className="text-sm">
          <span className="text-muted block">{t("ui.setup.currency_label")}</span>
          <select
            value={props.currencyCode}
            onChange={(event) => props.setCurrency(event.currentTarget.value)}
            className="border-line mt-1 w-full rounded-md border px-3 py-2"
          >
            {CURRENCIES.map((c) => (
              <option key={c.code} value={c.code}>
                {c.code}
              </option>
            ))}
          </select>
        </label>
        {props.currencyCode === "other" && (
          <label className="text-sm">
            <span className="text-muted block">{t("ui.setup.currency_symbol_label")}</span>
            <input
              type="text"
              value={props.currencySymbol}
              onChange={(event) => props.setCurrencySymbol(event.currentTarget.value)}
              className="border-line mt-1 w-full rounded-md border px-3 py-2"
            />
          </label>
        )}
        <label className="text-sm">
          <span className="text-muted block">{t("ui.setup.segment_label")}</span>
          <select
            value={props.segment}
            onChange={(event) => props.setSegment(event.currentTarget.value)}
            className="border-line mt-1 w-full rounded-md border px-3 py-2"
          >
            <option value="retail">{t("ui.setup.segments.retail")}</option>
            <option value="generic">{t("ui.setup.segments.generic")}</option>
          </select>
        </label>
      </div>
    </div>
  );
}

function PreviewTable({
  preview,
}: {
  preview: { month: string; revenue: number; cash: number }[];
}) {
  const { t } = useCopy();
  return (
    <div className="border-line bg-surface overflow-x-auto rounded-lg border p-4">
      <h3 className="text-sm font-medium">{t("ui.setup.preview_title")}</h3>
      <table className="mt-2 w-full text-left text-sm">
        <thead className="text-muted">
          <tr>
            <th className="py-1 pr-4 font-normal">{t("ui.setup.preview_columns.month")}</th>
            <th className="py-1 pr-4 font-normal">{t("ui.setup.preview_columns.revenue")}</th>
            <th className="py-1 font-normal">{t("ui.setup.preview_columns.cash")}</th>
          </tr>
        </thead>
        <tbody className="text-ink">
          {preview.map((row) => (
            <tr key={row.month} className="border-line border-t">
              <td className="py-1 pr-4">{row.month}</td>
              <td className="py-1 pr-4">{row.revenue}</td>
              <td className="py-1">{row.cash}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
