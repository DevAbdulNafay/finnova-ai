"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Check,
  Copy,
  ShieldCheck,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

import {
  getChatHistory,
  postChat,
  type ChatAnswerView,
  type MetricView,
  NotFoundError,
} from "@/lib/api";
import { useCopy } from "@/lib/copy";
import { splitSpans } from "@/lib/memo";
import { SourceChip } from "@/components/review/source-chip";

/**
 * The restricted client chat (docs/UI_SPEC.md section 6). The web app only
 * renders what the API returns: it never decides whether a question is allowed,
 * verifies a figure, or writes refusal text. Answers show metric chips;
 * refusals and out-of-scope replies use a distinct neutral style. The 20-question
 * cap and every gate/verify decision are the API's.
 */

interface Turn {
  role: "user" | "assistant";
  text: string;
  status?: string;
  spans?: ChatAnswerView["spans"];
  metrics?: Record<string, MetricView>;
}

const DEFAULT_STARTERS = [
  "Give me a full breakdown of our financial health",
  "Why is cash changing and how can we improve cash flow?",
  "Which costs grew faster than sales?",
];

export function ChatBox({
  workspaceId,
  token,
  initialQuestionsLeft,
  businessName,
  pendingPrompt,
  onPendingConsumed,
  onNotFound,
}: {
  workspaceId: string;
  token: string | null;
  initialQuestionsLeft?: number;
  businessName?: string;
  pendingPrompt?: { id: number; text: string } | null;
  onPendingConsumed?: () => void;
  onNotFound: () => void;
}) {
  const { t, raw } = useCopy();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [left, setLeft] = useState(initialQuestionsLeft);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [historyState, setHistoryState] = useState<"loading" | "ready" | "failed" | "invalid">(
    "loading",
  );
  const [reload, setReload] = useState(0);
  const endRef = useRef<HTMLDivElement>(null);
  const lastPromptIdRef = useRef<number | null>(null);

  const exhausted = left === 0;
  const disabled = busy || exhausted || historyState !== "ready" || !token;

  const onNotFoundRef = useRef(onNotFound);
  useEffect(() => {
    onNotFoundRef.current = onNotFound;
  }, [onNotFound]);

  useEffect(() => {
    let cancelled = false;
    if (!token) return;
    getChatHistory(workspaceId, token)
      .then((history) => {
        if (cancelled) return;
        setLeft(history.questions_left);
        setHistoryState("ready");
        const replayed: Turn[] = history.turns.map((turn) => ({
          role: turn.role === "assistant" ? "assistant" : "user",
          text: turn.text,
          status: turn.status ?? undefined,
          spans: turn.spans,
          metrics: turn.metrics,
        }));
        setTurns(replayed);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof NotFoundError) {
          setHistoryState("invalid");
          onNotFoundRef.current();
        } else {
          setHistoryState("failed");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [workspaceId, token, reload]);

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === "function") {
      endRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [turns.length, busy]);

  const rawSuggested = raw("ui.client.suggested") as string[] | undefined;
  const suggested =
    rawSuggested && rawSuggested.length > 0 ? rawSuggested : DEFAULT_STARTERS;

  const ask = useCallback(
    async (question: string) => {
      const text = question.trim();
      if (!text || disabled) return;
      setBusy(true);
      setDraft(text);
      setNotice("");
      try {
        const result = await postChat(workspaceId, token, text);
        if (!result.ok) {
          if (result.exhausted) setLeft(0);
          else if (result.retryAfter) setNotice(t("ui.client.chat_wait", { n: result.retryAfter }));
          else
            setNotice(
              t(result.status === 422 ? "ui.client.chat_invalid" : "ui.client.chat_temporary"),
            );
          return;
        }
        const a = result.answer;
        setLeft(a.questions_left);
        setDraft("");
        setTurns((prev) => [
          ...prev,
          { role: "user", text },
          { role: "assistant", text: a.text, status: a.status, spans: a.spans, metrics: a.metrics },
        ]);
      } catch (error) {
        if (error instanceof NotFoundError) {
          setHistoryState("invalid");
          onNotFoundRef.current();
          return;
        }
        setNotice(t("ui.client.chat_temporary"));
      } finally {
        setBusy(false);
      }
    },
    [disabled, token, workspaceId, t],
  );

  useEffect(() => {
    if (
      pendingPrompt &&
      historyState === "ready" &&
      !disabled &&
      lastPromptIdRef.current !== pendingPrompt.id
    ) {
      lastPromptIdRef.current = pendingPrompt.id;
      void ask(pendingPrompt.text);
      onPendingConsumed?.();
    }
  }, [pendingPrompt, historyState, disabled, ask, onPendingConsumed]);

  async function copyAnswer(text: string, idx: number) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx((curr) => (curr === idx ? null : curr)), 1500);
    } catch {
      /* clipboard may be restricted */
    }
  }

  if (historyState === "invalid" || !token) {
    return <p role="alert">{t("ui.client.chat_unavailable")}</p>;
  }
  if (historyState === "failed") {
    return (
      <div role="alert" className="border-line rounded-xl border bg-[#f8f7f4] p-4 text-sm">
        {t("ui.client.chat_history_error")}{" "}
        <button
          type="button"
          className="text-ink font-medium underline"
          onClick={() => {
            setHistoryState("loading");
            setReload((prev) => prev + 1);
          }}
        >
          {t("ui.client.chat_retry")}
        </button>
      </div>
    );
  }
  if (historyState === "loading") {
    return (
      <p role="status" className="text-muted py-8 text-center text-sm">
        {t("ui.loading")}
      </p>
    );
  }

  return (
    <section
      className="flex flex-col"
      aria-label={t("ui.client.chat_title")}
    >
      {/* Studio Header Bar */}
      <div className="border-line flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div className="flex items-center gap-3">
          <span className="bg-ink text-on-dark flex h-9 w-9 shrink-0 items-center justify-center rounded-xl">
            <Sparkles className="h-4 w-4" strokeWidth={1.75} />
          </span>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-ink text-sm font-semibold">{t("ui.client.chat_title")}</h2>
              <span className="inline-flex items-center gap-1.5 rounded-md bg-[#e5efe7] px-2 py-0.5 text-[11px] font-medium text-[#245c3e]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#245c3e]" aria-hidden />
                Finnova AI · Adaption Labs
              </span>
            </div>
            <p className="text-muted text-xs">
              {businessName
                ? `Grounded in ${businessName}'s verified report with agentic memory`
                : "Grounded in your approved report with numbers-locked verification"}
            </p>
          </div>
        </div>
        <span className="text-muted font-mono text-xs tabular-nums">
          {exhausted
            ? t("ui.client.no_questions_left")
            : t("ui.client.questions_left", { n: left ?? 0 })}
        </span>
      </div>

      {/* Conversation Canvas */}
      <div
        aria-live="polite"
        className="mt-4 max-h-[520px] min-h-[280px] space-y-4 overflow-y-auto pr-1"
      >
        {turns.length === 0 && (
          <div className="border-line rounded-2xl border bg-[#f8f7f4] p-5">
            <div className="flex items-start gap-3">
              <span className="bg-surface border-line text-teal mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border">
                <ShieldCheck className="h-4 w-4" strokeWidth={1.75} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-ink text-sm font-medium">
                  Ask Finnova AI anything about {businessName || "this report"}
                </p>
                <p className="text-muted mt-1 text-xs leading-relaxed">
                  Every figure in a reply is checked against your computed ledger before it appears.
                  Hover any highlighted figure to inspect its formula and period.
                </p>
              </div>
            </div>

            {suggested.length > 0 && (
              <div className="mt-4">
                <p className="text-muted text-xs font-medium">
                  {t("ui.client.suggested_title")}
                </p>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {suggested.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void ask(q)}
                      disabled={disabled}
                      className="border-line bg-surface text-ink hover:border-teal/60 hover:bg-teal-soft/40 flex items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left text-xs font-medium transition-colors disabled:opacity-50"
                    >
                      <span>{q}</span>
                      <ArrowUp className="text-muted h-3.5 w-3.5 shrink-0 rotate-45" />
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {turns.map((turn, index) =>
          turn.role === "user" ? (
            <div key={index} className="flex justify-end">
              <div className="bg-ink text-on-dark max-w-[82%] rounded-2xl rounded-tr-sm px-4 py-2.5 text-sm leading-relaxed">
                <p>{turn.text}</p>
              </div>
            </div>
          ) : (
            <div key={index} className="flex items-start gap-3">
              <span
                className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${
                  turn.status === "answered"
                    ? "bg-[#e4ebf5] text-[#34547a]"
                    : "bg-[#f2f1ec] text-[#686b78]"
                }`}
              >
                {turn.status === "answered" ? (
                  <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} />
                ) : (
                  <ShieldAlert className="h-3.5 w-3.5" strokeWidth={1.75} />
                )}
              </span>

              <div
                data-testid={`answer-${turn.status ?? "answered"}`}
                className={
                  turn.status === "answered"
                    ? "bg-surface border-line min-w-0 flex-1 rounded-2xl rounded-tl-sm border p-4 shadow-2xs"
                    : "bg-paper border-line text-muted min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-dashed p-4 text-sm"
                }
              >
                <div className="mb-2 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-ink text-xs font-semibold">Finnova AI</span>
                    {turn.status === "answered" &&
                      turn.spans &&
                      turn.spans.length > 0 && (
                        <span className="text-verified rounded bg-[#e5efe7] px-1.5 py-0.5 text-[11px] font-medium tabular-nums">
                          {turn.spans.length} verified{" "}
                          {turn.spans.length === 1 ? "figure" : "figures"}
                        </span>
                      )}
                  </div>
                  <button
                    type="button"
                    onClick={() => void copyAnswer(turn.text, index)}
                    aria-label="Copy answer"
                    className="text-muted hover:text-ink inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] transition-colors"
                  >
                    {copiedIdx === index ? (
                      <>
                        <Check className="h-3 w-3 text-[#245c3e]" />
                        <span>Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3" />
                        <span>Copy</span>
                      </>
                    )}
                  </button>
                </div>

                <p className="text-ink whitespace-pre-line text-sm leading-relaxed">
                  {turn.spans && turn.metrics
                    ? splitSpans(turn.text, turn.spans).map((segment, i) =>
                        segment.metricId ? (
                          <SourceChip
                            key={i}
                            text={segment.text}
                            metric={turn.metrics?.[segment.metricId]}
                          />
                        ) : (
                          <span key={i}>{segment.text}</span>
                        ),
                      )
                    : turn.text}
                </p>
              </div>
            </div>
          ),
        )}

        {busy && (
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#e4ebf5] text-[#34547a]">
              <Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} />
            </span>
            <div className="border-line bg-paper rounded-2xl rounded-tl-sm border px-4 py-3 text-xs text-[#686b78]">
              Analyzing verified figures and recovery levers...
            </div>
          </div>
        )}

        <div ref={endRef} />
      </div>

      {/* Notice */}
      {notice && (
        <p role="alert" className="text-danger mt-3 rounded-lg bg-[#fbeaea] px-3 py-2 text-xs">
          {notice}
        </p>
      )}

      {/* Docked Composer */}
      <form
        className="border-line bg-paper focus-within:border-teal mt-4 rounded-2xl border p-2 transition-colors"
        onSubmit={(e) => {
          e.preventDefault();
          void ask(draft);
        }}
      >
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          aria-label={t("ui.client.chat_placeholder")}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              void ask(draft);
            }
          }}
          maxLength={500}
          rows={2}
          disabled={disabled}
          placeholder={t("ui.client.chat_placeholder")}
          className="text-ink placeholder:text-muted w-full resize-none bg-transparent px-2.5 py-1.5 text-sm focus:outline-none disabled:opacity-50"
        />
        <div className="flex items-center justify-between gap-2 px-2 pt-1">
          <span className="text-muted hidden items-center gap-1.5 text-[11px] sm:inline-flex">
            <kbd className="border-line bg-surface text-ink rounded border px-1.5 py-0.5 font-mono text-[10px]">
              Enter
            </kbd>
            <span>to send</span>
          </span>
          <button
            type="submit"
            disabled={disabled || !draft.trim()}
            className="bg-ink text-on-dark hover:bg-[#32343c] ml-auto inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40"
          >
            <span>{busy ? t("ui.client.chat_sending") : t("ui.client.chat_send")}</span>
            <ArrowUp className="h-3.5 w-3.5" />
          </button>
        </div>
      </form>
    </section>
  );
}
