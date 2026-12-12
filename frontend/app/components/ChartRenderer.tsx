import { ChevronDown } from "lucide-react";
import { useState } from "react";
import type { CapitalStrings } from "../i18n";

export interface ChartCounts {
  numerator: number;
  denominator: number;
}

export interface ChartSeries {
  name: string;
  x: Array<string | number>;
  y: Array<number | null>;
  counts?: Array<ChartCounts | null> | null;
}

export interface ChartSpec {
  type: "bar" | "line" | "scatter" | "donut" | "heatmap";
  title: string;
  x_label: string;
  y_label: string;
  series: ChartSeries[];
  value_format?: "number" | "percent";
  orientation?: "vertical" | "horizontal";
  bar_mode?: "group" | "stack";
  row_label?: string | null;
}

const PALETTE = [
  "#1d6fd6",
  "#0f766e",
  "#d97706",
  "#6366f1",
  "#dc2626",
  "#0891b2",
  "#4f46e5",
  "#65a30d",
];

function formatValue(
  value: number | null,
  isPercent: boolean,
  counts?: ChartCounts | null,
): string {
  if (value === null) return "—";
  const rounded = Number.isInteger(value) ? String(value) : value.toFixed(1);
  const base = isPercent ? `${rounded} %` : rounded;
  if (counts) {
    return `${base} (${counts.numerator}/${counts.denominator})`;
  }
  return base;
}

export function ChartRenderer({
  spec,
  strings,
}: {
  spec: ChartSpec;
  strings: CapitalStrings;
}) {
  const [hovered, setHovered] = useState<string | null>(null);
  const [tableOpen, setTableOpen] = useState(false);

  const isPercent = spec.value_format === "percent";
  const allY = spec.series.flatMap((s) =>
    s.y.filter((v): v is number => v !== null),
  );
  const maxY = isPercent ? 100 : Math.max(1, ...allY);
  const categories = spec.series[0]?.x ?? [];

  const renderBarChart = () => {
    const horizontal = spec.orientation === "horizontal";
    if (horizontal) {
      return (
        <div className="space-y-2.5">
          {categories.map((cat, idx) => (
            <div key={String(cat)} className="space-y-1">
              <div className="flex items-baseline justify-between gap-2 text-xs">
                <span className="font-medium text-[var(--text-primary)]">
                  {String(cat)}
                </span>
                <span className="tabular-nums text-[var(--text-secondary)]">
                  {spec.series
                    .map((s) =>
                      formatValue(
                        s.y[idx] ?? null,
                        isPercent,
                        s.counts?.[idx] ?? null,
                      ),
                    )
                    .join(" · ")}
                </span>
              </div>
              <div className="space-y-1">
                {spec.series.map((s, sIdx) => {
                  const val = s.y[idx];
                  const pct =
                    val === null ? 0 : Math.min(100, Math.max(0, (val / maxY) * 100));
                  return (
                    <div
                      key={s.name}
                      className="h-3 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]"
                    >
                      <div
                        style={{
                          width: `${pct}%`,
                          backgroundColor: PALETTE[sIdx % PALETTE.length],
                        }}
                        className="h-full rounded-full transition-[width] duration-300 ease-out"
                      />
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      );
    }

    const width = 640;
    const height = 240;
    const padLeft = 48;
    const padRight = 16;
    const padTop = 16;
    const padBottom = 42;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;
    const groupW = plotW / Math.max(1, categories.length);
    const barW = Math.min(
      36,
      Math.max(8, (groupW * 0.72) / Math.max(1, spec.series.length)),
    );

    return (
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full overflow-visible"
        role="img"
        aria-label={spec.title}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = padTop + plotH * (1 - tick);
          const labelVal = Math.round(maxY * tick);
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="var(--border-subtle)"
                strokeDasharray={tick === 0 ? undefined : "3 3"}
              />
              <text
                x={padLeft - 8}
                y={y + 4}
                textAnchor="end"
                fontSize="10"
                fill="var(--text-muted)"
                className="tabular-nums"
              >
                {isPercent ? `${labelVal}%` : labelVal}
              </text>
            </g>
          );
        })}

        {categories.map((cat, idx) => {
          const groupCenter = padLeft + groupW * (idx + 0.5);
          const totalBarsW = barW * spec.series.length;
          return (
            <g key={String(cat)}>
              {spec.series.map((s, sIdx) => {
                const val = s.y[idx];
                if (val === null) return null;
                const barH = Math.max(2, (val / maxY) * plotH);
                const x = groupCenter - totalBarsW / 2 + sIdx * barW;
                const y = padTop + plotH - barH;
                const tip = `${s.name} · ${cat}: ${formatValue(
                  val,
                  isPercent,
                  s.counts?.[idx] ?? null,
                )}`;
                return (
                  <rect
                    key={s.name}
                    x={x}
                    y={y}
                    width={Math.max(4, barW - 2)}
                    height={barH}
                    rx={4}
                    fill={PALETTE[sIdx % PALETTE.length]}
                    onMouseEnter={() => setHovered(tip)}
                    onMouseLeave={() => setHovered(null)}
                    className="cursor-pointer transition-opacity duration-150 hover:opacity-85"
                  >
                    <title>{tip}</title>
                  </rect>
                );
              })}
              <text
                x={groupCenter}
                y={height - 14}
                textAnchor="middle"
                fontSize="10"
                fill="var(--text-secondary)"
              >
                {String(cat).slice(0, 16)}
              </text>
            </g>
          );
        })}
      </svg>
    );
  };

  const renderLineOrScatter = () => {
    const width = 640;
    const height = 240;
    const padLeft = 48;
    const padRight = 16;
    const padTop = 16;
    const padBottom = 38;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const xAt = (idx: number) =>
      categories.length <= 1
        ? padLeft + plotW / 2
        : padLeft + (idx / (categories.length - 1)) * plotW;
    const yAt = (val: number) => padTop + plotH - (val / maxY) * plotH;

    return (
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full overflow-visible"
        role="img"
        aria-label={spec.title}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = padTop + plotH * (1 - tick);
          const labelVal = Math.round(maxY * tick);
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="var(--border-subtle)"
                strokeDasharray={tick === 0 ? undefined : "3 3"}
              />
              <text
                x={padLeft - 8}
                y={y + 4}
                textAnchor="end"
                fontSize="10"
                fill="var(--text-muted)"
                className="tabular-nums"
              >
                {isPercent ? `${labelVal}%` : labelVal}
              </text>
            </g>
          );
        })}

        {spec.series.map((s, sIdx) => {
          const color = PALETTE[sIdx % PALETTE.length];
          const points = s.y
            .map((val, idx) =>
              val === null ? null : `${xAt(idx)},${yAt(val)}`,
            )
            .filter((p): p is string => p !== null)
            .join(" ");

          return (
            <g key={s.name}>
              {spec.type === "line" && points && (
                <polyline
                  fill="none"
                  stroke={color}
                  strokeWidth="2.5"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                  points={points}
                />
              )}
              {s.y.map((val, idx) => {
                if (val === null) return null;
                const tip = `${s.name} · ${categories[idx]}: ${formatValue(
                  val,
                  isPercent,
                  s.counts?.[idx] ?? null,
                )}`;
                return (
                  <circle
                    key={`${s.name}-${idx}`}
                    cx={xAt(idx)}
                    cy={yAt(val)}
                    r={4.5}
                    fill={color}
                    stroke="#ffffff"
                    strokeWidth="1.5"
                    onMouseEnter={() => setHovered(tip)}
                    onMouseLeave={() => setHovered(null)}
                    className="cursor-pointer"
                  >
                    <title>{tip}</title>
                  </circle>
                );
              })}
            </g>
          );
        })}

        {categories.map((cat, idx) => (
          <text
            key={String(cat)}
            x={xAt(idx)}
            y={height - 12}
            textAnchor="middle"
            fontSize="10"
            fill="var(--text-secondary)"
          >
            {String(cat).slice(0, 12)}
          </text>
        ))}
      </svg>
    );
  };

  const renderDonut = () => {
    const s = spec.series[0];
    if (!s) return null;
    const total = s.y.reduce<number>((sum, v) => sum + (v ?? 0), 0) || 1;
    let offset = 0;
    const radius = 58;
    const circumference = 2 * Math.PI * radius;

    return (
      <div className="flex flex-col items-center gap-4 sm:flex-row sm:justify-center">
        <svg viewBox="0 0 160 160" className="h-44 w-44 shrink-0">
          {s.y.map((val, idx) => {
            if (val === null || val <= 0) return null;
            const dash = (val / total) * circumference;
            const currentOffset = offset;
            offset += dash;
            const tip = `${categories[idx]}: ${formatValue(
              val,
              isPercent,
              s.counts?.[idx] ?? null,
            )}`;
            return (
              <circle
                key={String(categories[idx])}
                cx="80"
                cy="80"
                r={radius}
                fill="none"
                stroke={PALETTE[idx % PALETTE.length]}
                strokeWidth="22"
                strokeDasharray={`${dash} ${circumference - dash}`}
                strokeDashoffset={-currentOffset}
                transform="rotate(-90 80 80)"
                onMouseEnter={() => setHovered(tip)}
                onMouseLeave={() => setHovered(null)}
                className="cursor-pointer"
              >
                <title>{tip}</title>
              </circle>
            );
          })}
        </svg>
        <div className="space-y-1.5 text-xs">
          {categories.map((cat, idx) => (
            <div key={String(cat)} className="flex items-center gap-2">
              <span
                style={{ backgroundColor: PALETTE[idx % PALETTE.length] }}
                className="h-2.5 w-2.5 shrink-0 rounded-full"
              />
              <span className="text-[var(--text-primary)]">{String(cat)}</span>
              <span className="tabular-nums font-medium text-[var(--text-secondary)]">
                {formatValue(
                  s.y[idx] ?? null,
                  isPercent,
                  s.counts?.[idx] ?? null,
                )}
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-page)] p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">
          {spec.title}
        </h3>
        <span className="text-xs text-[var(--text-muted)]">
          {hovered || `${spec.x_label} · ${spec.y_label}`}
        </span>
      </div>

      {spec.series.length > 1 && spec.type !== "donut" && (
        <div className="flex flex-wrap gap-3 text-xs">
          {spec.series.map((s, idx) => (
            <span key={s.name} className="inline-flex items-center gap-1.5">
              <span
                style={{ backgroundColor: PALETTE[idx % PALETTE.length] }}
                className="h-2.5 w-2.5 rounded-full"
              />
              <span className="text-[var(--text-secondary)]">{s.name}</span>
            </span>
          ))}
        </div>
      )}

      {spec.type === "donut"
        ? renderDonut()
        : spec.type === "line" || spec.type === "scatter"
          ? renderLineOrScatter()
          : renderBarChart()}

      <div className="border-t border-[var(--border-subtle)] pt-2">
        <button
          type="button"
          onClick={() => setTableOpen((prev) => !prev)}
          aria-expanded={tableOpen}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent)] hover:underline"
        >
          <span>{strings.chartDataLabel}</span>
          <ChevronDown
            className={`h-3.5 w-3.5 transition-transform duration-150 ${
              tableOpen ? "rotate-180" : ""
            }`}
          />
        </button>

        {tableOpen && (
          <div className="mt-2 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
                  <th className="py-1.5 pr-3">{strings.seriesLabel}</th>
                  <th className="py-1.5 pr-3">{strings.categoryLabel}</th>
                  <th className="py-1.5">{strings.valueLabel}</th>
                </tr>
              </thead>
              <tbody>
                {spec.series.flatMap((s) =>
                  s.x.map((cat, idx) => (
                    <tr
                      key={`${s.name}-${cat}`}
                      className="border-b border-[var(--border-subtle)]/60"
                    >
                      <td className="py-1.5 pr-3 text-[var(--text-secondary)]">
                        {s.name}
                      </td>
                      <td className="py-1.5 pr-3 text-[var(--text-primary)]">
                        {String(cat)}
                      </td>
                      <td className="tabular-nums py-1.5 text-[var(--text-primary)]">
                        {s.y[idx] === null
                          ? strings.missingValue
                          : formatValue(
                              s.y[idx],
                              isPercent,
                              s.counts?.[idx] ?? null,
                            )}
                      </td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
