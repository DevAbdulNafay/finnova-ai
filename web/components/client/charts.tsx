"use client";

import {
  CartesianGrid,
  Line,
  ComposedChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useCopy } from "@/lib/copy";
import { monthLabel } from "@/lib/date";

/**
 * The two client-view charts (docs/UI_SPEC.md section 6), built only from the
 * API's stored monthly aggregates and computed projection. The web plots the
 * numbers and shows the API's `display` strings in tooltips; it never rounds or
 * formats a figure itself. Captions and legends are product copy.
 */

interface RevenuePoint {
  month: string;
  revenue: number | null;
  revenue_display: string | null;
  gross_margin_pct: number | null;
  gross_margin_display: string | null;
}

interface CashPoint {
  month: string;
  cash?: number | null;
  cash_display?: string | null;
  projected?: number | null;
  projected_display?: string | null;
}

interface Charts {
  revenue_margin: { points: RevenuePoint[] };
  cash: {
    history: { month: string; cash: number | null; cash_display: string | null }[];
    projection: { month: string; cash: number | null; cash_display: string | null }[];
    floor: { value: number; display: string } | null;
  };
}

const TEAL = "#0c7a7a";
const NAVY = "#0f2742";
const AMBER = "#8a5a00";
const DANGER = "#b42318";

function TipRow({ label, value }: { label: string; value: string | null | undefined }) {
  if (!value) return null;
  return (
    <p className="text-xs">
      <span className="text-muted">{label}:</span> <span className="text-ink font-medium">{value}</span>
    </p>
  );
}

export function ClientCharts({ charts }: { charts: Charts }) {
  const { t } = useCopy();

  const revenue = charts.revenue_margin.points;

  // Merge cash history and projection into one series so the dashed projection
  // line continues from the last actual month (connectNulls bridges the gap).
  const history = charts.cash.history;
  const projection = charts.cash.projection;
  const lastHistory = history[history.length - 1];
  const cashData: CashPoint[] = [
    ...history.map((p) => ({
      month: p.month,
      cash: p.cash,
      cash_display: p.cash_display,
      projected: null as number | null,
      projected_display: null as string | null,
    })),
    ...projection.map((p) => ({
      month: p.month,
      cash: null as number | null,
      cash_display: null as string | null,
      projected: p.cash,
      projected_display: p.cash_display,
    })),
  ];
  // Bridge the dashed projection line to the last actual cash point.
  if (lastHistory && projection.length > 0) {
    cashData[history.length - 1].projected = lastHistory.cash ?? null;
  }

  const floor = charts.cash.floor;
  const cashValues = [
    ...history.map((p) => p.cash ?? 0),
    ...projection.map((p) => p.cash ?? 0),
    ...(floor ? [floor.value] : []),
  ];
  const minCash = Math.min(0, ...cashValues);

  return (
    <div className="space-y-8">
      <figure>
        <figcaption className="text-ink text-base font-semibold">
          {t("ui.client.chart_revenue_title")}
        </figcaption>
        <div className="mt-2 h-64 w-full" data-testid="chart-revenue">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={revenue} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
              <CartesianGrid stroke="#eceef2" vertical={false} />
              <XAxis dataKey="month" tickFormatter={monthLabel} fontSize={12} />
              <YAxis yAxisId="rev" width={64} fontSize={12} />
              <YAxis yAxisId="margin" orientation="right" width={48} fontSize={12} unit="%" />
              <Tooltip
                content={({ active, payload, label }) =>
                  active && payload && payload.length ? (
                    <div className="border-line rounded-md border bg-white p-2 shadow">
                      <p className="text-ink text-xs font-semibold">{monthLabel(String(label))}</p>
                      <TipRow
                        label={t("ui.client.chart_legend_revenue")}
                        value={(payload[0]?.payload as RevenuePoint)?.revenue_display}
                      />
                      <TipRow
                        label={t("ui.client.chart_legend_margin")}
                        value={(payload[0]?.payload as RevenuePoint)?.gross_margin_display}
                      />
                    </div>
                  ) : null
                }
              />
              <Line
                yAxisId="rev"
                type="monotone"
                dataKey="revenue"
                stroke={TEAL}
                strokeWidth={2}
                dot={false}
                name={t("ui.client.chart_legend_revenue")}
              />
              <Line
                yAxisId="margin"
                type="monotone"
                dataKey="gross_margin_pct"
                stroke={NAVY}
                strokeWidth={2}
                strokeDasharray="4 2"
                dot={false}
                name={t("ui.client.chart_legend_margin")}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <figcaption className="text-muted mt-1 text-sm">
          {t("ui.client.chart_revenue_caption")}
        </figcaption>
      </figure>

      <figure>
        <figcaption className="text-ink text-base font-semibold">
          {t("ui.client.chart_cash_title")}
        </figcaption>
        <div className="mt-2 h-64 w-full" data-testid="chart-cash">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={cashData} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
              <CartesianGrid stroke="#eceef2" vertical={false} />
              <XAxis dataKey="month" tickFormatter={monthLabel} fontSize={12} />
              <YAxis width={64} fontSize={12} domain={[minCash, "auto"]} />
              <Tooltip
                content={({ active, payload, label }) =>
                  active && payload && payload.length ? (
                    <div className="border-line rounded-md border bg-white p-2 shadow">
                      <p className="text-ink text-xs font-semibold">{monthLabel(String(label))}</p>
                      <TipRow
                        label={t("ui.client.chart_legend_cash")}
                        value={(payload[0]?.payload as CashPoint)?.cash_display}
                      />
                      <TipRow
                        label={t("ui.client.chart_legend_projection")}
                        value={(payload[0]?.payload as CashPoint)?.projected_display}
                      />
                    </div>
                  ) : null
                }
              />
              {floor && (
                <ReferenceArea
                  y1={minCash}
                  y2={floor.value}
                  fill={DANGER}
                  fillOpacity={0.07}
                  ifOverflow="extendDomain"
                />
              )}
              {floor && (
                <ReferenceLine
                  y={floor.value}
                  stroke={AMBER}
                  strokeDasharray="3 3"
                  label={{
                    value: t("ui.client.chart_legend_floor"),
                    position: "insideBottomRight",
                    fontSize: 11,
                    fill: AMBER,
                  }}
                />
              )}
              <Line
                type="monotone"
                dataKey="cash"
                stroke={TEAL}
                strokeWidth={2}
                dot={false}
                connectNulls
                name={t("ui.client.chart_legend_cash")}
              />
              <Line
                type="monotone"
                dataKey="projected"
                stroke={TEAL}
                strokeWidth={2}
                strokeDasharray="5 4"
                dot={{ r: 2 }}
                connectNulls
                name={t("ui.client.chart_legend_projection")}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <figcaption className="text-muted mt-1 text-sm">
          {t("ui.client.chart_cash_caption")}
        </figcaption>
      </figure>
    </div>
  );
}
