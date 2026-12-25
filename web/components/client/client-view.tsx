"use client";

import { useEffect, useState } from "react";

import {
  downloadClientExport,
  getClientView,
  getPublicStatus,
  NotFoundError,
  type ClientView as ClientViewData,
} from "@/lib/api";
import { useCopy } from "@/lib/copy";
import { resolveClientToken } from "@/lib/token";
import { ChatBox } from "./chat-box";
import { ClientCharts } from "./charts";
import { ReadonlyMemo } from "./readonly-memo";

type Phase = "loading" | "locked" | "notfound" | "error" | "ready";

/**
 * The client page (docs/UI_SPEC.md section 6). It first asks the public status
 * endpoint whether the memo is approved (the only thing an unapproved page may
 * learn), shows the locked message if not, and otherwise loads the approved memo
 * with the client token. Every number and decision comes from the API.
 */
export function ClientView({ id }: { id: string }) {
  const { t, loaded } = useCopy();
  const [token, setToken] = useState<string | null>(null);
  const [view, setView] = useState<ClientViewData | null>(null);
  const [phase, setPhase] = useState<Phase>("loading");

  useEffect(() => {
    let active = true;
    const resolved = resolveClientToken(id);
    getPublicStatus(id)
      .then((status) => {
        if (!active) return;
        setToken(resolved);
        if (!status.approved) {
          setPhase("locked");
          return;
        }
        return getClientView(id, resolved).then((data) => {
          if (!active) return;
          setView(data);
          setPhase("ready");
        });
      })
      .catch((error) => {
        if (!active) return;
        setPhase(error instanceof NotFoundError ? "notfound" : "error");
      });
    return () => {
      active = false;
    };
  }, [id]);

  if (!loaded || phase === "loading") {
    return <p className="text-muted p-8 text-sm">{t("ui.loading")}</p>;
  }
  if (phase === "locked") {
    return (
      <main className="mx-auto max-w-[720px] p-8">
        <div className="border-line bg-surface rounded-lg border p-8 text-center">
          <p aria-hidden className="text-caution text-3xl">
            🔒
          </p>
          <h1 className="text-ink mt-3 text-xl font-semibold">{t("ui.client.locked_title")}</h1>
          <p className="text-muted mt-2">{t("locked_message")}</p>
        </div>
      </main>
    );
  }
  if (phase === "notfound") {
    return <p className="text-ink p-8">{t("ui.not_found")}</p>;
  }
  if (phase === "error" || !view) {
    return <p className="text-danger p-8">{t("error_generic")}</p>;
  }

  const name = typeof view.context.name === "string" ? view.context.name : "";

  return (
    <main className="mx-auto max-w-[760px] px-5 py-8">
      <ReadonlyMemo
        business={name}
        lastMonth={view.last_month}
        claims={view.memo.claims}
        metrics={view.metrics}
      />

      <section className="mt-10">
        <h2 className="text-ink text-base font-semibold">{t("ui.client.charts_title")}</h2>
        <div className="mt-3">
          <ClientCharts charts={view.charts as never} />
        </div>
      </section>

      <ChatBox
        workspaceId={id}
        token={token}
        initialQuestionsLeft={view.questions_left}
        onNotFound={() => setPhase("notfound")}
      />

      <div className="mt-10 flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => downloadClientExport(id, token)}
          className="border-teal text-teal hover:bg-teal-soft rounded-md border px-4 py-2 text-sm font-medium"
        >
          {t("ui.client.download_html")}
        </button>
      </div>

      <footer className="text-muted mt-8 border-t border-line pt-4 text-sm">
        {t("disclaimer")}
      </footer>
    </main>
  );
}
