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

export function ChartRenderer({
  spec,
  strings,
  language,
}: {
  spec: ChartSpec;
  strings: CapitalStrings;
  language: "fr" | "en";
}) {
  const [hovered, setHovered] = useState<string | null>(null);
  const [tableOpen, setTableOpen] = useState(false);

  const locale = language === "fr" ? "fr-CA" : "en-CA";
  const numeric = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 });
  const percent = new Intl.NumberFormat(locale, {
    style: "percent",
    maximumFractionDigits: 1,
  });
  const formatValue = (
    value: number | null,
    asPercent: boolean,
    counts?: ChartCounts | null,
  ) => {
    if (value == null) return strings.missingValue;
    const base = asPercent
      ? percent.format(value / 100)
      : numeric.format(value);
    return counts
      ? `${base} (${numeric.format(counts.numerator)}/${numeric.format(counts.denominator)})`
      : base;
  };
  // One Tab stop per chart. Arrow keys move between the individual marks.
  let mark = 0;
  const pointProps = (tip: string) => ({
    tabIndex: mark++ === 0 ? 0 : -1,
    onKeyDown: (event: React.KeyboardEvent<SVGElement>) => {
      const step =
        event.key === "ArrowRight" || event.key === "ArrowDown"
          ? 1
          : event.key === "ArrowLeft" || event.key === "ArrowUp"
            ? -1
            : 0;
      if (!step) return;
      const points = Array.from(
        event.currentTarget.ownerSVGElement?.querySelectorAll<SVGElement>(
          '[role="img"]',
        ) ?? [],
      );
      if (!points.length) return;
      event.preventDefault();
      points[
        (points.indexOf(event.currentTarget) + step + points.length) %
          points.length
      ].focus();
    },
    role: "img",
    "aria-label": tip,
    onFocus: () => setHovered(tip),
    onBlur: () => setHovered(null),
    onPointerDown: () => setHovered(tip),
    onMouseEnter: () => setHovered(tip),
    onMouseLeave: () => setHovered(null),
  });
  const [limit, setLimit] = useState(50);
  const rows = tableOpen
    ? spec.series.flatMap((s) => s.x.map((cat, idx) => ({ s, cat, idx })))
    : [];
  const isPercent = spec.value_format === "percent";
  const allY = spec.series.flatMap((s) =>
    s.y.filter((v): v is number => v !== null),
  );
  const stacked = spec.type === "bar" && spec.bar_mode === "stack";
  const categories = [...new Set(spec.series.flatMap((s) => s.x))];
  const bars =
    spec.type === "bar"
      ? spec.series.map((s) => {
          const groups = new Map<string | number, number[]>();
          s.x.forEach((category, index) => {
            const indices = groups.get(category) ?? [];
            if (s.y[index] !== null) indices.push(index);
            groups.set(category, indices);
          });
          const aligned = categories.map(
            (category) => groups.get(category) ?? [],
          );
          return {
            ...s,
            y: aligned.map((indices) => {
              if (!indices.length) return null;
              if (!stacked) return s.y[indices[0]];
              return indices.reduce((sum, i) => sum + (s.y[i] ?? 0), 0);
            }),
            counts: aligned.map((indices) =>
              indices.length === 1 ? (s.counts?.[indices[0]] ?? null) : null,
            ),
          };
        })
      : spec.series;
  const totals = stacked
    ? categories.map((_, i) => bars.reduce((sum, s) => sum + (s.y[i] ?? 0), 0))
    : allY;
  const maxY = Math.max(isPercent ? 100 : 1, ...totals);

  const renderHeatmap = () => {
    const low = Math.min(...allY);
    const range = Math.max(...allY) - low;
    return (
      <div className="overflow-x-auto">
        <table className="w-full text-xs tabular-nums" aria-label={spec.title}>
          <thead>
            <tr>
              <th scope="col">{spec.row_label ?? strings.seriesLabel}</th>
              {categories.map((cat) => (
                <th key={cat} scope="col" className="p-2">
                  {cat}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {spec.series.map((s) => (
              <tr key={s.name}>
                <th scope="row" className="p-2 text-left">
                  {s.name}
                </th>
                {s.y.map((value, i) => (
                  <td
                    key={i}
                    className="p-2 text-center whitespace-nowrap"
                    style={{
                      backgroundColor:
                        value === null
                          ? undefined
                          : `rgb(29 111 214 / ${0.08 + 0.38 * (range ? (value - low) / range : 0.5)})`,
                    }}
                  >
                    {formatValue(value, isPercent, s.counts?.[i])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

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
                  {bars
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
              <div
                className={
                  stacked ? "flex overflow-hidden rounded-sm" : "space-y-1"
                }
              >
                {bars.map((s, sIdx) => {
                  const val = s.y[idx];
                  const pct =
                    val === null
                      ? 0
                      : Math.min(100, Math.max(0, (val / maxY) * 100));
                  return (
                    <div
                      key={s.name}
                      style={stacked ? { width: `${pct}%` } : undefined}
                      className="h-3 w-full overflow-hidden rounded-sm bg-[var(--bg-subtle)]"
                    >
                      <div
                        style={{
                          width: stacked ? "100%" : `${pct}%`,
                          backgroundColor: PALETTE[sIdx % PALETTE.length],
                        }}
                        className="h-full rounded-sm"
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
      Math.max(8, (groupW * 0.72) / (stacked ? 1 : Math.max(1, bars.length))),
    );

    return (
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full overflow-visible"
        role="group"
        aria-label={spec.title}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = padTop + plotH * (1 - tick);
          const labelVal = maxY * tick;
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
                {formatValue(labelVal, isPercent)}
              </text>
            </g>
          );
        })}

        {categories.map((cat, idx) => {
          const groupCenter = padLeft + groupW * (idx + 0.5);
          const totalBarsW = barW * (stacked ? 1 : bars.length);
          let base = padTop + plotH;
          return (
            <g key={String(cat)}>
              {bars.map((s, sIdx) => {
                const val = s.y[idx];
                if (val === null) return null;
                const barH = Math.max(0, (val / maxY) * plotH);
                const x =
                  groupCenter - totalBarsW / 2 + (stacked ? 0 : sIdx * barW);
                const y = base - barH;
                if (stacked) base = y;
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
                    rx={stacked ? 0 : 2}
                    fill={PALETTE[sIdx % PALETTE.length]}
                    {...pointProps(tip)}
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
        role="group"
        aria-label={spec.title}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = padTop + plotH * (1 - tick);
          const labelVal = maxY * tick;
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
                {formatValue(labelVal, isPercent)}
              </text>
            </g>
          );
        })}

        {spec.series.map((s, sIdx) => {
          const color = PALETTE[sIdx % PALETTE.length];
          const points = s.y
            .map((val, idx) =>
              val === null
                ? null
                : `${xAt(categories.indexOf(s.x[idx]))},${yAt(val)}`,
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
                const tip = `${s.name} · ${s.x[idx]}: ${formatValue(
                  val,
                  isPercent,
                  s.counts?.[idx] ?? null,
                )}`;
                return (
                  <circle
                    key={`${s.name}-${idx}`}
                    cx={xAt(categories.indexOf(s.x[idx]))}
                    cy={yAt(val)}
                    r={4.5}
                    fill={color}
                    stroke="#ffffff"
                    strokeWidth="1.5"
                    {...pointProps(tip)}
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
                {...pointProps(tip)}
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
                className="h-2.5 w-2.5 shrink-0 rounded-[2px]"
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
    <div className="space-y-3 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-page)] p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-balance wrap-anywhere text-sm font-semibold text-[var(--text-primary)]">
          {spec.title}
        </h2>
        <span className="text-xs text-[var(--text-muted)]">
          {hovered || `${spec.x_label} · ${spec.y_label}`}
        </span>
      </div>

      {spec.series.length > 1 &&
        spec.type !== "donut" &&
        spec.type !== "heatmap" && (
          <div className="flex flex-wrap gap-3 text-xs">
            {spec.series.map((s, idx) => (
              <span key={s.name} className="inline-flex items-center gap-1.5">
                <span
                  style={{ backgroundColor: PALETTE[idx % PALETTE.length] }}
                  className="h-2.5 w-2.5 rounded-[2px]"
                />
                <span className="text-[var(--text-secondary)]">{s.name}</span>
              </span>
            ))}
          </div>
        )}

      {spec.type === "heatmap"
        ? renderHeatmap()
        : spec.type === "donut"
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
                {rows.slice(0, limit).map(({ s, cat, idx }) => (
                  <tr
                    key={`${s.name}-${cat}-${idx}`}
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
                ))}
              </tbody>
            </table>
            {limit < rows.length && (
              <button
                className="p-2 text-sm hover:underline"
                onClick={() => setLimit(limit + 50)}
              >
                {language === "fr" ? "Afficher la suite" : "Show More"}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
