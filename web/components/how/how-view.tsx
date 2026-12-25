"use client";

import { useEffect, useState } from "react";

import { getHealth, type Health } from "@/lib/api";
import { useCopy } from "@/lib/copy";

/**
 * The "How it works" page (docs/UI_SPEC.md section 8). Short and honest: the
 * pipeline, what the AI does and deliberately does not do, the exact models and
 * services the API reports, limitations, the synthetic-data statement, the
 * privacy statement (verbatim from the API copy, which mirrors SPEC section 9),
 * and links. All text comes from GET /api/copy; model names from GET /api/health.
 */
export function HowView() {
  const { t, raw, loaded } = useCopy();
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((h) => active && setHealth(h))
      .catch(() => active && setHealth(null));
    return () => {
      active = false;
    };
  }, []);

  if (!loaded) return <p className="text-muted p-8 text-sm">{t("ui.loading")}</p>;

  const steps = (raw("ui.how.steps") as string[] | undefined) ?? [];
  const aiDoes = (raw("ui.how.ai_does") as string[] | undefined) ?? [];
  const aiDoesNot = (raw("ui.how.ai_does_not") as string[] | undefined) ?? [];
  const limitations = (raw("ui.how.limitations") as string[] | undefined) ?? [];
  const privacy = (raw("ui.how.privacy") as string[] | undefined) ?? [];

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <h1 className="text-ink text-3xl font-semibold">{t("ui.how.title")}</h1>

      <section className="mt-8">
        <h2 className="text-ink text-lg font-semibold">{t("ui.how.pipeline_title")}</h2>
        <Pipeline steps={steps} />
      </section>

      <div className="mt-8 grid gap-6 md:grid-cols-2">
        <section className="border-line bg-surface rounded-lg border p-4">
          <h2 className="text-verified text-base font-semibold">{t("ui.how.ai_does_title")}</h2>
          <ul className="text-ink mt-2 list-disc space-y-1 pl-5 text-sm">
            {aiDoes.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
        <section className="border-line bg-surface rounded-lg border p-4">
          <h2 className="text-danger text-base font-semibold">{t("ui.how.ai_does_not_title")}</h2>
          <ul className="text-ink mt-2 list-disc space-y-1 pl-5 text-sm">
            {aiDoesNot.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      </div>

      <section className="mt-8">
        <h2 className="text-ink text-lg font-semibold">{t("ui.how.models_title")}</h2>
        {health ? (
          <dl className="text-muted mt-2 grid grid-cols-1 gap-1 text-sm sm:grid-cols-2">
            <Row label={t("ui.how.models.narration")} value={health.narration_model} />
            <Row label={t("ui.how.models.chat")} value={health.chat_model} />
            <Row label={t("ui.how.models.number_mode")} value={health.number_mode} />
            <Row label={t("ui.how.models.prompt_narrate")} value={health.prompt_versions.narrate} />
            <Row label={t("ui.how.models.prompt_chat")} value={health.prompt_versions.chat} />
          </dl>
        ) : (
          <p className="text-muted mt-2 text-sm">{t("ui.sidebar.api_status")}: offline</p>
        )}
      </section>

      <section className="mt-8">
        <h2 className="text-ink text-lg font-semibold">{t("ui.how.limitations_title")}</h2>
        <ul className="text-ink mt-2 list-disc space-y-1 pl-5 text-sm">
          {limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section className="mt-8">
        <h2 className="text-ink text-lg font-semibold">{t("ui.how.data_title")}</h2>
        <p className="text-ink mt-2 text-sm">{t("ui.how.data_statement")}</p>
      </section>

      <section className="mt-8">
        <h2 className="text-ink text-lg font-semibold">{t("ui.how.privacy_title")}</h2>
        <ul className="text-ink mt-2 list-disc space-y-1 pl-5 text-sm">
          {privacy.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section className="mt-8">
        <h2 className="text-ink text-lg font-semibold">{t("ui.how.links_title")}</h2>
        <div className="mt-2 flex gap-4 text-sm">
          <a className="text-teal underline" href={t("ui.how.repo_url")}>
            {t("ui.how.repo_link")}
          </a>
          <a className="text-teal underline" href={t("ui.how.eval_url")}>
            {t("ui.how.eval_link")}
          </a>
        </div>
      </section>
    </main>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-line py-1">
      <dt>{label}</dt>
      <dd className="text-ink font-mono text-xs">{value}</dd>
    </div>
  );
}

/** A compact inline-SVG left-to-right pipeline of the named steps. */
function Pipeline({ steps }: { steps: string[] }) {
  if (steps.length === 0) return null;
  const boxW = 150;
  const boxH = 60;
  const gap = 28;
  const width = steps.length * boxW + (steps.length - 1) * gap;
  const height = 90;
  return (
    <div className="mt-3 overflow-x-auto">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width={width}
        height={height}
        role="img"
        aria-label="Pipeline"
        className="max-w-none"
      >
        {steps.map((step, i) => {
          const x = i * (boxW + gap);
          const y = 15;
          return (
            <g key={i}>
              <rect
                x={x}
                y={y}
                width={boxW}
                height={boxH}
                rx={8}
                fill="#ffffff"
                stroke="#d9dde5"
              />
              <text x={x + boxW / 2} y={y + boxH / 2} textAnchor="middle" fontSize="11" fill="#0f2742">
                {wrap(step).map((line, j, arr) => (
                  <tspan key={j} x={x + boxW / 2} dy={j === 0 ? -(arr.length - 1) * 6 : 12}>
                    {line}
                  </tspan>
                ))}
              </text>
              {i < steps.length - 1 && (
                <path
                  d={`M ${x + boxW} ${y + boxH / 2} l ${gap} 0`}
                  stroke="#0c7a7a"
                  strokeWidth={2}
                  markerEnd="url(#arrow)"
                />
              )}
            </g>
          );
        })}
        <defs>
          <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#0c7a7a" />
          </marker>
        </defs>
      </svg>
    </div>
  );
}

/** Wrap a step label into at most three short lines for the SVG box. */
function wrap(text: string, max = 22): string[] {
  const words = text.split(" ");
  const lines: string[] = [];
  let line = "";
  for (const word of words) {
    if ((line + " " + word).trim().length > max) {
      if (line) lines.push(line.trim());
      line = word;
    } else {
      line = `${line} ${word}`;
    }
  }
  if (line) lines.push(line.trim());
  return lines.slice(0, 3);
}
