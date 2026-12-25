"use client";

import { useEffect, useState } from "react";

import { getHealth, type Health } from "@/lib/api";

type State =
  | { kind: "loading" }
  | { kind: "ok"; health: Health }
  | { kind: "error" };

export function HealthCard() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;

    getHealth()
      .then((health) => {
        if (!cancelled) {
          setState({ kind: "ok", health });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setState({ kind: "error" });
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  if (state.kind === "loading") {
    return <p className="text-sm text-gray-600">Checking the API…</p>;
  }

  if (state.kind === "error") {
    return <p className="text-sm text-red-700">The API is not reachable.</p>;
  }

  const { health } = state;

  return (
    <section className="rounded-lg border border-gray-200 p-6">
      <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-2 text-sm">
        <dt className="font-medium">Status</dt>
        <dd>{health.status}</dd>
        <dt className="font-medium">Narration model</dt>
        <dd>{health.narration_model}</dd>
        <dt className="font-medium">Chat model</dt>
        <dd>{health.chat_model}</dd>
        <dt className="font-medium">Number mode</dt>
        <dd>{health.number_mode}</dd>
        <dt className="font-medium">Prompt versions</dt>
        <dd>
          {health.prompt_versions.narrate} / {health.prompt_versions.chat}
        </dd>
      </dl>
    </section>
  );
}
