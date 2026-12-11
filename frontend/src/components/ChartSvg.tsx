import React, { useMemo, useState } from 'react';

export interface ChartSeries {
  id: string;
  label: string;
  color: string;
  points: { x: number; y: number }[];
  mode?: 'line' | 'scatter' | 'line+scatter' | 'dashed';
  width?: number;
}

export interface VerticalMarker {
  x: number;
  label: string;
  color: string;
}

interface ChartSvgProps {
  title: string;
  xLabel: string;
  yLabel: string;
  series: ChartSeries[];
  vMarkers?: VerticalMarker[];
  height?: number;
  emptyText?: string;
}

export const ChartSvg: React.FC<ChartSvgProps> = ({
  title,
  xLabel,
  yLabel,
  series,
  vMarkers = [],
  height = 360,
  emptyText = 'Нет данных для отображения графика',
}) => {
  const [hoverX, setHoverX] = useState<number | null>(null);
  const [hiddenIds, setHiddenIds] = useState<Record<string, boolean>>({});

  const W = 760;
  const H = height;
  const padL = 62;
  const padR = 22;
  const padT = 30;
  const padB = 42;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const visibleSeries = useMemo(
    () => series.filter((s) => !hiddenIds[s.id] && s.points.length > 0),
    [series, hiddenIds]
  );

  const bounds = useMemo(() => {
    const allX: number[] = [];
    const allY: number[] = [];
    for (const s of visibleSeries) {
      for (const p of s.points) {
        if (Number.isFinite(p.x) && Number.isFinite(p.y)) {
          allX.push(p.x);
          allY.push(p.y);
        }
      }
    }
    for (const m of vMarkers) {
      if (Number.isFinite(m.x)) allX.push(m.x);
    }
    if (allX.length === 0 || allY.length === 0) {
      return { xMin: -1, xMax: 1, yMin: 0, yMax: 1, empty: true };
    }
    let xMin = Math.min(...allX);
    let xMax = Math.max(...allX);
    let yMin = Math.min(...allY);
    let yMax = Math.max(...allY);
    if (xMin === xMax) {
      xMin -= 1;
      xMax += 1;
    }
    if (yMin === yMax) {
      yMin -= 0.5;
      yMax += 0.5;
    }
    const dx = (xMax - xMin) * 0.05;
    const dy = (yMax - yMin) * 0.08;
    return {
      xMin: xMin - dx,
      xMax: xMax + dx,
      yMin: yMin - dy,
      yMax: yMax + dy,
      empty: false,
    };
  }, [visibleSeries, vMarkers]);

  const toPxX = (x: number) =>
    padL + ((x - bounds.xMin) / (bounds.xMax - bounds.xMin)) * plotW;
  const toPxY = (y: number) =>
    padT + plotH - ((y - bounds.yMin) / (bounds.yMax - bounds.yMin)) * plotH;

  const xTicks = useMemo(() => {
    const count = 6;
    return Array.from({ length: count + 1 }, (_, i) => {
      const val = bounds.xMin + ((bounds.xMax - bounds.xMin) * i) / count;
      return { val, px: toPxX(val) };
    });
  }, [bounds]);

  const yTicks = useMemo(() => {
    const count = 5;
    return Array.from({ length: count + 1 }, (_, i) => {
      const val = bounds.yMin + ((bounds.yMax - bounds.yMin) * i) / count;
      return { val, px: toPxY(val) };
    });
  }, [bounds]);

  const fmtNum = (v: number) => {
    const av = Math.abs(v);
    if (av === 0) return '0';
    if (av < 0.01 || av >= 10000) return v.toExponential(2);
    if (av < 1) return v.toFixed(3);
    if (av < 100) return v.toFixed(2);
    return v.toFixed(1);
  };

  const hoverInfo = useMemo(() => {
    if (hoverX === null || bounds.empty) return null;
    const items: { label: string; color: string; x: number; y: number }[] = [];
    for (const s of visibleSeries) {
      let best = s.points[0];
      let bestDist = Math.abs(best.x - hoverX);
      for (const p of s.points) {
        const d = Math.abs(p.x - hoverX);
        if (d < bestDist) {
          bestDist = d;
          best = p;
        }
      }
      items.push({ label: s.label, color: s.color, x: best.x, y: best.y });
    }
    return items;
  }, [hoverX, visibleSeries, bounds.empty]);

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (bounds.empty) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const svgX = ((e.clientX - rect.left) / rect.width) * W;
    if (svgX < padL || svgX > W - padR) {
      setHoverX(null);
      return;
    }
    const dataX = bounds.xMin + ((svgX - padL) / plotW) * (bounds.xMax - bounds.xMin);
    setHoverX(dataX);
  };

  return (
    <div className="bg-[#181818] border border-[#3a3a3a] rounded p-2 flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 px-1 pb-1.5">
        <span className="text-xs font-medium text-[#d8d8d8]">{title}</span>
        <div className="flex flex-wrap items-center gap-2">
          {series.map((s) => {
            const hidden = !!hiddenIds[s.id];
            return (
              <button
                key={s.id}
                type="button"
                onClick={() =>
                  setHiddenIds((prev) => ({ ...prev, [s.id]: !prev[s.id] }))
                }
                className={`flex items-center gap-1.5 text-[11px] px-1.5 py-0.5 rounded border transition-colors ${
                  hidden
                    ? 'border-[#333] text-[#666] bg-[#1e1e1e]'
                    : 'border-[#3c3c3c] text-[#cccccc] bg-[#252525] hover:bg-[#2d2d2d]'
                }`}
              >
                <span
                  className="inline-block w-2.5 h-2.5 rounded-xs"
                  style={{ backgroundColor: hidden ? '#555' : s.color }}
                />
                <span>{s.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="relative w-full overflow-hidden">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="w-full h-auto block select-none cursor-crosshair"
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setHoverX(null)}
        >
          {/* Plot background */}
          <rect
            x={padL}
            y={padT}
            width={plotW}
            height={plotH}
            fill="#141414"
            stroke="#363636"
            strokeWidth={1}
          />

          {/* Gridlines & ticks */}
          {xTicks.map((t, i) => (
            <g key={`xt-${i}`}>
              <line
                x1={t.px}
                y1={padT}
                x2={t.px}
                y2={padT + plotH}
                stroke="#262626"
                strokeWidth={1}
              />
              <text
                x={t.px}
                y={padT + plotH + 15}
                textAnchor="middle"
                fill="#999999"
                fontSize={10}
                fontFamily="monospace"
              >
                {fmtNum(t.val)}
              </text>
            </g>
          ))}
          {yTicks.map((t, i) => (
            <g key={`yt-${i}`}>
              <line
                x1={padL}
                y1={t.px}
                x2={padL + plotW}
                y2={t.px}
                stroke="#262626"
                strokeWidth={1}
              />
              <text
                x={padL - 6}
                y={t.px + 3}
                textAnchor="end"
                fill="#999999"
                fontSize={10}
                fontFamily="monospace"
              >
                {fmtNum(t.val)}
              </text>
            </g>
          ))}

          {/* Axis labels */}
          <text
            x={padL + plotW / 2}
            y={H - 6}
            textAnchor="middle"
            fill="#b0b0b0"
            fontSize={11}
          >
            {xLabel}
          </text>
          <text
            x={14}
            y={padT + plotH / 2}
            textAnchor="middle"
            fill="#b0b0b0"
            fontSize={11}
            transform={`rotate(-90 14 ${padT + plotH / 2})`}
          >
            {yLabel}
          </text>

          {/* Zero reference line if in range */}
          {bounds.xMin < 0 && bounds.xMax > 0 && (
            <line
              x1={toPxX(0)}
              y1={padT}
              x2={toPxX(0)}
              y2={padT + plotH}
              stroke="#333333"
              strokeDasharray="2 3"
            />
          )}
          {bounds.yMin < 0 && bounds.yMax > 0 && (
            <line
              x1={padL}
              y1={toPxY(0)}
              x2={padL + plotW}
              y2={toPxY(0)}
              stroke="#333333"
              strokeDasharray="2 3"
            />
          )}

          {/* Vertical tolerance markers */}
          {vMarkers.map((m, idx) => {
            const px = toPxX(m.x);
            if (px < padL || px > padL + plotW) return null;
            return (
              <g key={`vm-${idx}`}>
                <line
                  x1={px}
                  y1={padT}
                  x2={px}
                  y2={padT + plotH}
                  stroke={m.color}
                  strokeWidth={1.5}
                  strokeDasharray="5 4"
                />
                <text
                  x={px + 4}
                  y={padT + 14 + (idx % 2) * 12}
                  fill={m.color}
                  fontSize={10}
                  fontFamily="monospace"
                >
                  {m.label}
                </text>
              </g>
            );
          })}

          {/* Series */}
          {!bounds.empty &&
            visibleSeries.map((s) => {
              const mode = s.mode ?? 'line';
              const showLine = mode === 'line' || mode === 'line+scatter' || mode === 'dashed';
              const showDots = mode === 'scatter' || mode === 'line+scatter';
              const pathD = s.points
                .map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${toPxX(p.x).toFixed(1)} ${toPxY(p.y).toFixed(1)}`)
                .join(' ');
              return (
                <g key={s.id}>
                  {showLine && (
                    <path
                      d={pathD}
                      fill="none"
                      stroke={s.color}
                      strokeWidth={s.width ?? 1.8}
                      strokeDasharray={mode === 'dashed' ? '6 4' : undefined}
                    />
                  )}
                  {showDots &&
                    s.points.map((p, idx) => (
                      <circle
                        key={idx}
                        cx={toPxX(p.x)}
                        cy={toPxY(p.y)}
                        r={2.8}
                        fill={s.color}
                      />
                    ))}
                </g>
              );
            })}

          {/* Hover crosshair */}
          {hoverX !== null && !bounds.empty && (
            <line
              x1={toPxX(hoverX)}
              y1={padT}
              x2={toPxX(hoverX)}
              y2={padT + plotH}
              stroke="#777777"
              strokeWidth={1}
              strokeDasharray="3 3"
            />
          )}

          {bounds.empty && (
            <text
              x={padL + plotW / 2}
              y={padT + plotH / 2}
              textAnchor="middle"
              fill="#777777"
              fontSize={12}
            >
              {emptyText}
            </text>
          )}
        </svg>

        {hoverInfo && hoverInfo.length > 0 && (
          <div className="mt-1 px-2 py-1 bg-[#202020] border border-[#333] rounded text-[11px] font-mono-tech flex flex-wrap gap-x-4 gap-y-1">
            <span className="text-[#9e9e9e]">
              {xLabel}: <strong className="text-white">{fmtNum(hoverInfo[0].x)}</strong>
            </span>
            {hoverInfo.slice(0, 5).map((item, idx) => (
              <span key={idx} style={{ color: item.color }}>
                {item.label}: <strong>{fmtNum(item.y)}</strong>
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
