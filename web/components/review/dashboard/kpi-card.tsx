"use client";

import { AlertCircle, ArrowUpRight, Calendar, Clock, ShieldCheck } from "lucide-react";
import { Bar, BarChart, Cell, Line, LineChart, ResponsiveContainer } from "recharts";

import type { MetricView } from "@/lib/api";

/** One report point for a mini chart. Only the number is plotted; labels come from the API. */
export interface SeriesPoint {
  label: string;
  value: number | null;
}

/**
 * Card 1 (FINNOVA-style Alert / Headline Value Card):
 * Light surface card with circular alert icon, big tabular figure,
 * period subtitle, and a clean visual status strip at the bottom.
 */
export function ValueCard({
  metric,
  findingsCount = 0,
  highCount = 0,
}: {
  metric: MetricView;
  findingsCount?: number;
  highCount?: number;
}) {
  return (
    <div className="bg-surface border-line flex flex-col justify-between rounded-3xl border p-5 shadow-sm transition-shadow hover:shadow-md">
      <div>
        <div className="flex items-start justify-between gap-2">
          <p className="text-ink text-sm font-medium">{metric.label}</p>
          <span
            aria-hidden
            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
              highCount > 0 ? "bg-danger-soft text-danger" : "bg-accent-soft text-accent"
            }`}
          >
            <AlertCircle className="h-4 w-4" />
          </span>
        </div>
        <p className="text-ink mt-3 text-3xl font-bold tracking-tight tabular-nums">
          {metric.display ?? "—"}
        </p>
        <p className="text-muted mt-1.5 text-xs">{metric.period_label}</p>
      </div>

      {/* Bottom visual status strip (FINNOVA Card 1 balance) */}
      <div className="bg-surface-2 mt-5 flex items-center justify-between rounded-2xl px-3.5 py-2.5">
        <span className="text-muted text-xs font-medium">Detected signals</span>
        <div className="flex items-center gap-1.5">
          {highCount > 0 && (
            <span className="bg-danger-soft text-danger rounded-full px-2 py-0.5 text-[11px] font-semibold">
              {highCount} high
            </span>
          )}
          <span className="bg-surface text-ink rounded-full px-2 py-0.5 text-[11px] font-semibold shadow-2xs">
            {findingsCount} total
          </span>
        </div>
      </div>
    </div>
  );
}

/**
 * Card 2 (FINNOVA-style Violet Bar Chart Card):
 * Rounded-top bars with the latest bar highlighted in solid #6b4eff.
 */
export function BarCard({ metric, series }: { metric: MetricView; series: SeriesPoint[] }) {
  const last = series.length - 1;
  return (
    <div className="bg-surface border-line flex flex-col justify-between rounded-3xl border p-5 shadow-sm transition-shadow hover:shadow-md">
      <div>
        <div className="flex items-start justify-between gap-2">
          <p className="text-ink text-sm font-medium">{metric.label}</p>
          <span
            aria-hidden
            className="bg-accent-soft text-accent flex h-8 w-8 shrink-0 items-center justify-center rounded-full"
          >
            <Calendar className="h-4 w-4" />
          </span>
        </div>
        <p className="text-ink mt-3 text-3xl font-bold tracking-tight tabular-nums">
          {metric.display ?? "—"}
        </p>
        <p className="text-muted mt-1 text-xs">{metric.period_label}</p>
      </div>

      <div className="mt-3">
        <div className="h-22 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={series} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
              <Bar dataKey="value" radius={[6, 6, 6, 6]} isAnimationActive={false}>
                {series.map((point, index) => (
                  <Cell
                    key={`${point.label}-${index}`}
                    fill={
                      index === last
                        ? "#202126"
                        : index >= last - 2
                          ? "#6d5cae"
                          : "#e9e5f4"
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="text-muted mt-2 flex justify-between text-[10px] font-medium uppercase">
          <span>{series[0]?.label ?? ""}</span>
          <span>{series[Math.floor(last / 2)]?.label ?? ""}</span>
          <span className="text-accent font-semibold">{series[last]?.label ?? ""}</span>
        </div>
      </div>
    </div>
  );
}

/**
 * Card 3 (FINNOVA-style Line Chart Card):
 * Smooth violet line with hollow white-filled circle markers.
 */
export function LineCard({ metric, series }: { metric: MetricView; series: SeriesPoint[] }) {
  return (
    <div className="bg-surface border-line flex flex-col justify-between rounded-3xl border p-5 shadow-sm transition-shadow hover:shadow-md">
      <div>
        <div className="flex items-start justify-between gap-2">
          <p className="text-ink text-sm font-medium">{metric.label}</p>
          <span
            aria-hidden
            className="bg-verified-soft text-verified flex h-8 w-8 shrink-0 items-center justify-center rounded-full"
          >
            <Clock className="h-4 w-4" />
          </span>
        </div>
        <p className="text-ink mt-3 text-3xl font-bold tracking-tight tabular-nums">
          {metric.display ?? "—"}
        </p>
        <p className="text-muted mt-1 text-xs">{metric.period_label}</p>
      </div>

      <div className="mt-3 h-24 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={series} margin={{ top: 8, right: 8, bottom: 4, left: 8 }}>
            <Line
              type="monotone"
              dataKey="value"
              stroke="#245c3e"
              strokeWidth={2.5}
              dot={{ r: 3.5, fill: "#ffffff", stroke: "#245c3e", strokeWidth: 2 }}
              activeDot={{ r: 5, fill: "#245c3e" }}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/**
 * Card 4 (FINNOVA-style Summary & 3-Tile Card):
 * Light card with green shield + diagonal arrow button, headline figure + status pill,
 * 3 vertical rounded mini-cards (center one in solid #6b4eff violet), and a dark pill CTA.
 */
export function TileCard({
  metric,
  tiles,
  approved,
  onAction,
}: {
  metric: MetricView;
  tiles: MetricView[];
  approved?: boolean;
  onAction?: () => void;
}) {
  return (
    <div className="bg-surface border-line flex flex-col justify-between rounded-3xl border p-5 shadow-sm transition-shadow hover:shadow-md">
      <div>
        <div className="flex items-start justify-between gap-2">
          <p className="text-ink text-sm font-medium">{metric.label}</p>
          <div className="flex items-center gap-1.5">
            <span
              aria-hidden
              className="bg-verified-soft text-verified flex h-8 w-8 items-center justify-center rounded-full"
            >
              <ShieldCheck className="h-4 w-4" />
            </span>
            {onAction && (
              <button
                type="button"
                onClick={onAction}
                aria-label="Go to approval"
                className="border-line text-ink hover:border-accent flex h-8 w-8 items-center justify-center rounded-full border transition-colors"
              >
                <ArrowUpRight className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2.5">
          <p className="text-ink text-3xl font-bold tracking-tight tabular-nums">
            {metric.display ?? "—"}
          </p>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
              approved
                ? "bg-verified-soft text-verified"
                : "bg-surface-2 text-muted border-line border"
            }`}
          >
            {approved ? "Approved" : "Ready"}
          </span>
        </div>
      </div>

      {/* 3 vertical rounded mini-cards (middle card highlighted in violet, FINNOVA style) */}
      <div className="mt-4 grid grid-cols-3 items-end gap-2">
        {tiles.slice(0, 3).map((tile, idx) => {
          const highlighted = idx === 1;
          return (
            <div
              key={tile.key}
              className={`rounded-2xl px-2.5 py-3 transition-transform ${
                highlighted
                  ? "bg-[#e9e5f4] text-[#202126] shadow-xs"
                  : "bg-[#f8f7f4] text-[#202126] border-line border"
              }`}
            >
              <p
                className={`truncate text-[10px] font-medium ${
                  highlighted ? "text-[#4b3f72]" : "text-muted"
                }`}
              >
                {tile.label}
              </p>
              <p className="mt-1 truncate text-xs font-bold tabular-nums">
                {tile.display ?? "—"}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
