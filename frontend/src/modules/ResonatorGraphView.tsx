import React, { useEffect, useMemo, useState } from 'react';
import { LineChart, Database } from 'lucide-react';
import { Specification } from '../types/morion';
import { ChartSeries, ChartSvg, VerticalMarker } from '../components/ChartSvg';
import { tchxApi, TchxAnalysis, TchxResonator } from '../api/tchx';
import { statsApi } from '../api/stats';

interface ResonatorGraphViewProps {
  specs: Specification[];
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

type CurveParam = 'fPpm' | 'flPpm' | 'rOhm' | 'qK' | 'c0Pf' | 'cqFf' | 'lMh' | 'rbOhm';

const CURVE_PARAMS: { key: CurveParam; label: string; unit: string }[] = [
  { key: 'fPpm', label: 'F (без нагрузки)', unit: 'ppm' },
  { key: 'flPpm', label: 'FL (с нагрузкой)', unit: 'ppm' },
  { key: 'rOhm', label: 'R (сопротивление)', unit: 'Ом' },
  { key: 'qK', label: 'Добротность Q', unit: 'Qx1000' },
  { key: 'c0Pf', label: 'C0, пФ', unit: 'пФ' },
  { key: 'cqFf', label: 'Cq, фФ', unit: 'фФ' },
  { key: 'lMh', label: 'L, мГн', unit: 'мГн' },
  { key: 'rbOhm', label: 'Rb (мода B)', unit: 'Ом' },
];

const SERIES_COLORS = [
  '#dc1e1e',
  '#1ea01e',
  '#3868e0',
  '#dcb41e',
  '#1eb4b4',
  '#c828b4',
];

export const ResonatorGraphView: React.FC<ResonatorGraphViewProps> = ({
  specs,
  onLog,
}) => {
  const [source, setSource] = useState<'Все' | 'Основная' | 'Временная' | 'Архивная'>('Все');
  const [spc, setSpc] = useState<string>(specs[0]?.name ?? 'Etalon');
  const [msk, setMsk] = useState<string>('CSV-debug-mask');
  const [curveParam, setCurveParam] = useState<CurveParam>('fPpm');
  const [degree, setDegree] = useState<number>(3);
  const [intervalA, setIntervalA] = useState<number>(-60);
  const [intervalB, setIntervalB] = useState<number>(85);
  const [excludeEdges, setExcludeEdges] = useState<boolean>(true);
  const [showApprox, setShowApprox] = useState<boolean>(true);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);

  // Данные с backend: резонаторы, кривые ТЧХ (psidatatemp) и расчёт метрик
  const [resonators, setResonators] = useState<TchxResonator[]>([]);
  const [mskOptions, setMskOptions] = useState<string[]>(['Все']);
  const [curves, setCurves] = useState<Record<string, [number, number][]>>({});
  const [analyses, setAnalyses] = useState<TchxAnalysis[]>([]);
  const [loading, setLoading] = useState<boolean>(false);

  // Список резонаторов и доступные партии МСК спецификации (с backend)
  useEffect(() => {
    let alive = true;
    tchxApi
      .resonators(spc, msk, source)
      .then((resp) => {
        if (!alive) return;
        setResonators(resp.resonators);
        setSelectedIds([]);
      })
      .catch((e) => onLog('ResonatorGraph', `Не удалось загрузить резонаторы: ${(e as Error).message}`, 'error'));
    statsApi
      .batches(spc)
      .then((resp) => {
        if (!alive) return;
        setMskOptions(['Все', ...resp.batches.map((b) => b.msk)]);
      })
      .catch(() => {
        // список партий — вспомогательный фильтр; ошибка уже залогирована выше
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spc, msk, source, onLog]);

  const matchingResonators = resonators;

  const activeResonators = useMemo(() => {
    const picked = matchingResonators.filter((r) => selectedIds.includes(r.id));
    if (picked.length > 0) return picked;
    return matchingResonators.slice(0, 3);
  }, [matchingResonators, selectedIds]);

  const toggleResonator = (id: number) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 6) return [...prev.slice(1), id];
      return [...prev, id];
    });
  };

  // Кривые выбранных резонаторов (GET /api/tchx/curves)
  useEffect(() => {
    const ids = activeResonators.map((r) => r.id);
    if (ids.length === 0) {
      setCurves({});
      return;
    }
    let alive = true;
    setLoading(true);
    tchxApi
      .curves(ids, curveParam)
      .then((resp) => {
        if (alive) setCurves(resp.curves);
      })
      .catch((e) => onLog('ResonatorGraph', `Не удалось загрузить кривые: ${(e as Error).message}`, 'error'))
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeResonators, curveParam, onLog]);

  // Расчёт метрик на backend (POST /api/tchx/analyze: МНК 2–5, Mono, Jump, экстремумы)
  useEffect(() => {
    const items = activeResonators
      .map((r) => ({ id: r.id, points: curves[String(r.id)] }))
      .filter((c) => Array.isArray(c.points) && c.points.length >= 2);
    if (items.length === 0) {
      setAnalyses([]);
      return;
    }
    let alive = true;
    setLoading(true);
    tchxApi
      .analyze({
        curves: items,
        degree,
        a: intervalA,
        b: intervalB,
        excludeEdges,
        approxStep: 1.0,
        param: curveParam,
      })
      .then((resp) => {
        if (alive) setAnalyses(resp.results);
      })
      .catch((e) => onLog('ResonatorGraph', `Ошибка расчёта: ${(e as Error).message}`, 'error'))
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [curves, degree, intervalA, intervalB, excludeEdges, curveParam, onLog]);

  const analysisRows = useMemo(() => {
    return activeResonators
      .map((res, idx) => {
        const analysis = analyses.find((a) => a.id === res.id);
        if (!analysis) return null;
        const measPts = (curves[String(res.id)] ?? []).map(([x, y]) => ({ x, y }));
        return {
          res,
          color: SERIES_COLORS[idx % SERIES_COLORS.length],
          measPts,
          approxPts: analysis.approx.map(([x, y]) => ({ x, y })),
          analysis,
        };
      })
      .filter((row): row is NonNullable<typeof row> => row !== null);
  }, [activeResonators, analyses, curves]);

  const chartSeries: ChartSeries[] = useMemo(() => {
    const out: ChartSeries[] = [];
    for (const row of analysisRows) {
      out.push({
        id: `meas-${row.res.id}`,
        label: `${row.res.nRaw} (изм.)`,
        color: row.color,
        points: row.measPts,
        mode: showApprox ? 'scatter' : 'line+scatter',
      });
      if (showApprox) {
        out.push({
          id: `fit-${row.res.id}`,
          label: `${row.res.nRaw} (P${degree})`,
          color: row.color,
          points: row.approxPts,
          mode: 'line',
          width: 1.8,
        });
      }
    }
    return out;
  }, [analysisRows, showApprox, degree]);

  const vMarkers: VerticalMarker[] = useMemo(
    () => [
      { x: intervalA, label: `A=${intervalA}°C`, color: '#5fa8e6' },
      { x: intervalB, label: `B=${intervalB}°C`, color: '#5fa8e6' },
    ],
    [intervalA, intervalB]
  );

  const paramInfo = CURVE_PARAMS.find((p) => p.key === curveParam)!;

  const handleLoadRealBatch = () => {
    setSource('Все');
    setSpc('Etalon');
    setMsk('CSV-debug-mask');
    setSelectedIds([]);
    onLog('ResonatorGraph', 'Загружена реальная партия CSV-debug-mask (debug_data_before_mask.csv)', 'success');
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      {/* LEFT PANEL: Параметры и выбор номеров */}
      <aside className="lg:col-span-3 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col gap-2.5 min-h-0">
        <div className="flex items-center justify-between border-b border-[#333] pb-1">
          <span className="text-xs font-semibold text-[#e2e2e2] flex items-center gap-1.5">
            <LineChart className="w-3.5 h-3.5 text-[#87cefa]" /> Управление графиком
          </span>
          <button
            type="button"
            onClick={handleLoadRealBatch}
            className="text-[11px] px-2 py-0.5 rounded bg-[#7fffd4]/20 hover:bg-[#7fffd4]/30 border border-[#7fffd4]/40 text-[#9cfce0] flex items-center gap-1 cursor-pointer"
          >
            <Database className="w-3 h-3" />
            <span>CSV (48 шт)</span>
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Источник данных</label>
            <select
              value={source}
              onChange={(e) => setSource(e.target.value as typeof source)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {['Все', 'Основная', 'Временная', 'Архивная'].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Спецификация</label>
            <select
              value={spc}
              onChange={(e) => {
                setSpc(e.target.value);
                setMsk('Все');
                setSelectedIds([]);
              }}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {Array.from(new Set(specs.filter((s) => !s.deleted).map((s) => s.name))).map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">МСК</label>
            <select
              value={msk}
              onChange={(e) => {
                setMsk(e.target.value);
                setSelectedIds([]);
              }}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {mskOptions.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Параметр</label>
            <select
              value={curveParam}
              onChange={(e) => setCurveParam(e.target.value as CurveParam)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {CURVE_PARAMS.map((p) => (
                <option key={p.key} value={p.key}>{p.label}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Степень</label>
            <select
              value={degree}
              onChange={(e) => setDegree(Number(e.target.value))}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs font-mono-tech"
            >
              {[2, 3, 4, 5].map((d) => (
                <option key={d} value={d}>n = {d}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">A (°C)</label>
            <input
              type="number"
              value={intervalA}
              onChange={(e) => setIntervalA(Number(e.target.value))}
              className="w-full bg-[#1a1a1a] border border-[#444] rounded px-2 py-1 text-xs font-mono-tech"
            />
          </div>
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">B (°C)</label>
            <input
              type="number"
              value={intervalB}
              onChange={(e) => setIntervalB(Number(e.target.value))}
              className="w-full bg-[#1a1a1a] border border-[#444] rounded px-2 py-1 text-xs font-mono-tech"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-3 text-[11px]">
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={showApprox}
              onChange={(e) => setShowApprox(e.target.checked)}
            />
            <span>Полином МНК</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={excludeEdges}
              onChange={(e) => setExcludeEdges(e.target.checked)}
            />
            <span>Исключать края [A, B]</span>
          </label>
        </div>

        <div className="text-[11px] text-[#9e9e9e] flex justify-between">
          <span>Номера резонаторов (до 6 на график):</span>
          <span className="font-mono-tech">{matchingResonators.length} шт.</span>
        </div>

        <div className="flex-1 overflow-y-auto border border-[#333] bg-[#181818] rounded divide-y divide-[#252525] min-h-[160px]">
          {matchingResonators.map((r) => {
            const active = activeResonators.some((ar) => ar.id === r.id);
            return (
              <button
                key={r.id}
                type="button"
                onClick={() => toggleResonator(r.id)}
                className={`w-full px-2.5 py-1.5 text-left text-xs flex items-center justify-between cursor-pointer ${
                  active ? 'bg-[#2a455e] text-white' : 'hover:bg-[#222222] text-[#c8c8c8]'
                }`}
              >
                <span className="font-mono-tech">{r.nRaw}</span>
                <span className="text-[11px] font-mono-tech flex items-center gap-2">
                  <span className="text-[#9e9e9e]">{r.slotName}</span>
                  <span className={r.status === 'Годен' ? 'text-[#38bd71]' : 'text-[#ff7878]'}>
                    {r.Fr.toFixed(2)} ppm
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      </aside>

      {/* RIGHT PANEL: Plot + Calculated Polynomial Metrics */}
      <div className="lg:col-span-9 flex flex-col gap-2.5 min-h-0">
        <ChartSvg
          title={`ТЧХ резонаторов — ${paramInfo.label} (полином степени ${degree})${loading ? ' · загрузка…' : ''}`}
          xLabel="Температура T, °C"
          yLabel={`${paramInfo.label}, ${paramInfo.unit}`}
          series={chartSeries}
          vMarkers={vMarkers}
          height={370}
        />

        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex-1 overflow-auto">
          <div className="text-xs font-semibold text-[#e2e2e2] mb-2">
            Расчётные метрики МНК на интервале [{intervalA} °C ; {intervalB} °C]
          </div>
          <table className="w-full text-xs font-mono-tech border-collapse">
            <thead className="bg-[#2a2a2a] text-[#c8c8c8]">
              <tr>
                <th className="text-left px-2 py-1.5 border-b border-[#3a3a3a]">Номер</th>
                <th className="text-left px-2 py-1.5 border-b border-[#3a3a3a]">МСК</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Монотонность</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">T(Mono)</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Jump (+)</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">T(+)</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Jump (−)</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">T(−)</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">T max</th>
                <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">T min</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#292929] bg-[#181818]">
              {analysisRows.map((row) => (
                <tr key={row.res.id} className="hover:bg-[#222222]">
                  <td className="px-2 py-1.5 flex items-center gap-2">
                    <span
                      className="w-2.5 h-2.5 rounded-xs inline-block"
                      style={{ backgroundColor: row.color }}
                    />
                    <span>{row.res.nRaw}</span>
                  </td>
                  <td className="px-2 py-1.5 text-[#9e9e9e]">{row.res.msk}</td>
                  <td className="px-2 py-1.5 text-right font-semibold text-[#87cefa]">
                    {row.analysis.mono.delta.toFixed(3)}
                  </td>
                  <td className="px-2 py-1.5 text-right text-[#9e9e9e]">
                    {row.analysis.mono.tAtMax !== null ? `${row.analysis.mono.tAtMax}°C` : '—'}
                  </td>
                  <td className="px-2 py-1.5 text-right text-[#f0c05a]">
                    {row.analysis.jumps.jumpPlus.toFixed(3)}
                  </td>
                  <td className="px-2 py-1.5 text-right text-[#9e9e9e]">
                    {row.analysis.jumps.tPlus !== null ? `${row.analysis.jumps.tPlus}°C` : '—'}
                  </td>
                  <td className="px-2 py-1.5 text-right text-[#f0c05a]">
                    {row.analysis.jumps.jumpMinus.toFixed(3)}
                  </td>
                  <td className="px-2 py-1.5 text-right text-[#9e9e9e]">
                    {row.analysis.jumps.tMinus !== null ? `${row.analysis.jumps.tMinus}°C` : '—'}
                  </td>
                  <td className="px-2 py-1.5 text-right">
                    {row.analysis.extremes.tMax !== null ? `${row.analysis.extremes.tMax.toFixed(1)}°C` : '—'}
                  </td>
                  <td className="px-2 py-1.5 text-right">
                    {row.analysis.extremes.tMin !== null ? `${row.analysis.extremes.tMin.toFixed(1)}°C` : '—'}
                  </td>
                </tr>
              ))}
              {analysisRows.length === 0 && (
                <tr>
                  <td colSpan={10} className="px-2 py-4 text-center text-[#777]">
                    {loading ? 'Расчёт на сервере…' : 'Выберите резонаторы слева'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
};
