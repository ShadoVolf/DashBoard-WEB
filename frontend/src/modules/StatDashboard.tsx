import React, { useEffect, useMemo, useState } from 'react';
import { Download, Filter, BarChart3, CheckSquare, Square } from 'lucide-react';
import { ParameterKey, ResonatorRecord, Specification } from '../types/morion';
import { MEASURE_SLOTS } from '../data/mockDatabase';
import { computeSlotStats, gaussianKde } from '../utils/mathEngine';
import { ChartSeries, ChartSvg, VerticalMarker } from '../components/ChartSvg';

interface StatDashboardProps {
  records: ResonatorRecord[];
  specs: Specification[];
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

const PARAM_OPTIONS: { key: ParameterKey; label: string; unit: string }[] = [
  { key: 'Fr', label: 'Fr (ppm)', unit: 'ppm' },
  { key: 'Fs', label: 'Fs (ppm)', unit: 'ppm' },
  { key: 'FL', label: 'FL (ppm)', unit: 'ppm' },
  { key: 'R', label: 'R (Ом)', unit: 'Ом' },
  { key: 'C0', label: 'C0 (пФ)', unit: 'пФ' },
  { key: 'C1', label: 'C1 (фФ)', unit: 'фФ' },
  { key: 'L1', label: 'L1 (мГн)', unit: 'мГн' },
  { key: 'Q', label: 'Q (×1000)', unit: 'k' },
];

const SLOT_COLORS = ['#5fa8e6', '#38bd71', '#f0a848', '#cc99ff', '#ff6b6b'];

export const StatDashboard: React.FC<StatDashboardProps> = ({
  records,
  specs,
  onLog,
}) => {
  const activeSpecs = useMemo(() => specs.filter((s) => !s.deleted), [specs]);

  const [selectedType, setSelectedType] = useState<string>('Все');
  const [selectedNominal, setSelectedNominal] = useState<string>('Все');
  const [nomSearch, setNomSearch] = useState<string>('');
  const [selectedSpecName, setSelectedSpecName] = useState<string>(
    activeSpecs[0]?.name ?? 'Etalon'
  );

  const [mskSearch, setMskSearch] = useState<string>('');
  const [mskViewMode, setMskViewMode] = useState<'all' | 'added'>('all');
  const [lastN, setLastN] = useState<number>(5);
  const [selectedMsks, setSelectedMsks] = useState<string[]>([]);

  const [enabledSlots, setEnabledSlots] = useState<Record<number, boolean>>({
    1: true,
    2: true,
    3: true,
    4: false,
    5: true,
  });
  const [paramKey, setParamKey] = useState<ParameterKey>('Fr');
  const [clearAnomalies, setClearAnomalies] = useState<boolean>(true);
  const [withoutCapMode, setWithoutCapMode] = useState<boolean>(false);
  const [resultMode, setResultMode] = useState<'slots' | 'msk'>('slots');
  const [mskDetailSlotId, setMskDetailSlotId] = useState<number>(5);

  const resonatorTypes = useMemo(
    () => ['Все', ...Array.from(new Set(activeSpecs.map((s) => s.nameR)))],
    [activeSpecs]
  );
  const nominals = useMemo(
    () => ['Все', ...Array.from(new Set(activeSpecs.map((s) => s.nominal)))],
    [activeSpecs]
  );

  const filteredSpecs = useMemo(() => {
    const q = nomSearch.trim().toLowerCase();
    return activeSpecs.filter((s) => {
      if (selectedType !== 'Все' && s.nameR !== selectedType) return false;
      if (selectedNominal !== 'Все' && s.nominal !== selectedNominal) return false;
      if (q && !s.name.toLowerCase().includes(q) && !s.spcCode.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [activeSpecs, selectedType, selectedNominal, nomSearch]);

  useEffect(() => {
    if (filteredSpecs.length > 0 && !filteredSpecs.some((s) => s.name === selectedSpecName)) {
      setSelectedSpecName(filteredSpecs[0].name);
    }
  }, [filteredSpecs, selectedSpecName]);

  const currentSpec = useMemo(
    () => activeSpecs.find((s) => s.name === selectedSpecName) ?? activeSpecs[0],
    [activeSpecs, selectedSpecName]
  );

  // All MSK batches for selected spec, sorted newest first
  const specMskMeta = useMemo(() => {
    const map = new Map<string, { msk: string; date: string; count: number; slots: number[] }>();
    for (const r of records) {
      if (r.spc !== selectedSpecName) continue;
      const cur = map.get(r.msk);
      if (!cur) {
        map.set(r.msk, { msk: r.msk, date: r.date, count: 1, slots: [r.slotId] });
      } else {
        cur.count++;
        if (!cur.slots.includes(r.slotId)) cur.slots.push(r.slotId);
      }
    }
    return Array.from(map.values()).sort((a, b) => b.date.localeCompare(a.date));
  }, [records, selectedSpecName]);

  useEffect(() => {
    const validSet = new Set(specMskMeta.map((m) => m.msk));
    setSelectedMsks((prev) => {
      const kept = prev.filter((m) => validSet.has(m));
      if (kept.length > 0) return kept;
      return specMskMeta.slice(0, 2).map((m) => m.msk);
    });
  }, [specMskMeta]);

  const visibleMsks = useMemo(() => {
    const q = mskSearch.trim().toLowerCase();
    return specMskMeta.filter((m) => {
      if (mskViewMode === 'added' && !selectedMsks.includes(m.msk)) return false;
      if (q && !m.msk.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [specMskMeta, mskSearch, mskViewMode, selectedMsks]);

  const toggleMsk = (msk: string) => {
    setSelectedMsks((prev) =>
      prev.includes(msk) ? prev.filter((x) => x !== msk) : [...prev, msk]
    );
  };

  const normForParam = currentSpec?.norms[paramKey];
  const lowerBound = normForParam?.use ? normForParam.min : null;
  const upperBound = normForParam?.use ? normForParam.max : null;

  const extractVal = (r: ResonatorRecord): number => {
    if (withoutCapMode && paramKey === 'FL') return r.Fr;
    return r[paramKey];
  };

  // Filtered records for chosen spec + MSK(s)
  const mskFilteredRecords = useMemo(() => {
    const mskSet = new Set(selectedMsks);
    return records.filter((r) => r.spc === selectedSpecName && mskSet.has(r.msk));
  }, [records, selectedSpecName, selectedMsks]);

  // Compute slot-level stats & KDE series
  const slotResults = useMemo(() => {
    return MEASURE_SLOTS.filter((slot) => enabledSlots[slot.id]).map((slot, idx) => {
      const vals = mskFilteredRecords
        .filter((r) => r.slotId === slot.id)
        .map(extractVal);
      const { stats, cleanedValues } = computeSlotStats(
        vals,
        lowerBound,
        upperBound,
        clearAnomalies
      );
      const kde = cleanedValues.length >= 2 ? gaussianKde(cleanedValues, 160) : { xs: [], ys: [] };
      return {
        slot,
        color: SLOT_COLORS[idx % SLOT_COLORS.length],
        stats,
        kde,
      };
    });
  }, [mskFilteredRecords, enabledSlots, paramKey, withoutCapMode, lowerBound, upperBound, clearAnomalies]);

  // Compute per-MSK breakdown for chosen detail slot
  const mskResults = useMemo(() => {
    return selectedMsks.map((msk, idx) => {
      const vals = mskFilteredRecords
        .filter((r) => r.msk === msk && r.slotId === mskDetailSlotId)
        .map(extractVal);
      const { stats, cleanedValues } = computeSlotStats(
        vals,
        lowerBound,
        upperBound,
        clearAnomalies
      );
      const kde = cleanedValues.length >= 2 ? gaussianKde(cleanedValues, 160) : { xs: [], ys: [] };
      return {
        msk,
        color: SLOT_COLORS[idx % SLOT_COLORS.length],
        stats,
        kde,
      };
    });
  }, [selectedMsks, mskFilteredRecords, mskDetailSlotId, paramKey, withoutCapMode, lowerBound, upperBound, clearAnomalies]);

  const chartSeries: ChartSeries[] = useMemo(() => {
    if (resultMode === 'slots') {
      return slotResults
        .filter((r) => r.kde.xs.length > 0)
        .map((r) => ({
          id: `slot-${r.slot.id}`,
          label: `${r.slot.name} (n=${r.stats.total})`,
          color: r.color,
          points: r.kde.xs.map((x, i) => ({ x, y: r.kde.ys[i] })),
          mode: 'line',
        }));
    }
    return mskResults
      .filter((r) => r.kde.xs.length > 0)
      .map((r) => ({
        id: `msk-${r.msk}`,
        label: `${r.msk} (n=${r.stats.total})`,
        color: r.color,
        points: r.kde.xs.map((x, i) => ({ x, y: r.kde.ys[i] })),
        mode: 'line',
      }));
  }, [resultMode, slotResults, mskResults]);

  const vMarkers: VerticalMarker[] = useMemo(() => {
    const out: VerticalMarker[] = [];
    if (lowerBound !== null) out.push({ x: lowerBound, label: `Мин ${lowerBound}`, color: '#ff6b6b' });
    if (upperBound !== null) out.push({ x: upperBound, label: `Макс ${upperBound}`, color: '#ff6b6b' });
    return out;
  }, [lowerBound, upperBound]);

  const exportCsv = () => {
    const rows =
      resultMode === 'slots'
        ? slotResults.map((r) => ({ name: r.slot.name, ...r.stats }))
        : mskResults.map((r) => ({ name: r.msk, ...r.stats }));
    const header = [
      'Замер/МСК',
      'Макс',
      'Мин',
      'Среднее',
      'Медиана',
      'СКО',
      'Нижняя граница',
      'Верхняя граница',
      'Аномальные',
      'Вне нормы',
      'Всего',
      'Выход годных %',
    ];
    const csvLines = [
      header.join(';'),
      ...rows.map((r) =>
        [
          r.name,
          r.max.toFixed(3),
          r.min.toFixed(3),
          r.mean.toFixed(3),
          r.median.toFixed(3),
          r.std.toFixed(3),
          r.lowerBound ?? '-',
          r.upperBound ?? '-',
          r.anomalCount,
          r.badCount,
          r.total,
          r.yieldPct.toFixed(2),
        ].join(';')
      ),
    ];
    const blob = new Blob(['\uFEFF' + csvLines.join('\n')], {
      type: 'text/csv;charset=utf-8;',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Morion_Stat_${selectedSpecName}_${paramKey}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    onLog('Statistik', `Экспортирована сводка ${selectedSpecName} (${paramKey})`, 'success');
  };

  const paramMeta = PARAM_OPTIONS.find((p) => p.key === paramKey)!;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      {/* LEFT COLUMN: Выбор номенклатуры + Выбор МСК */}
      <div className="lg:col-span-3 flex flex-col gap-2.5 min-h-0">
        {/* Номенклатура */}
        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-2.5 space-y-2">
          <div className="text-xs font-semibold text-[#e2e2e2] border-b border-[#333] pb-1">
            Выбор номенклатуры
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Тип резонатора</label>
              <select
                value={selectedType}
                onChange={(e) => setSelectedType(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs text-[#e0e0e0]"
              >
                {resonatorTypes.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Номинал</label>
              <select
                value={selectedNominal}
                onChange={(e) => setSelectedNominal(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs text-[#e0e0e0]"
              >
                {nominals.map((n) => (
                  <option key={n} value={n}>{n}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Поиск спецификации</label>
            <input
              type="text"
              value={nomSearch}
              onChange={(e) => setNomSearch(e.target.value)}
              placeholder="Фильтр по имени или коду..."
              className="w-full bg-[#1a1a1a] border border-[#444] rounded px-2 py-1 text-xs text-[#e0e0e0]"
            />
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Спецификация</label>
            <select
              value={selectedSpecName}
              onChange={(e) => setSelectedSpecName(e.target.value)}
              className="w-full bg-[#2a2a2a] border border-[#5181ad] rounded px-2 py-1 text-xs font-medium text-white"
            >
              {filteredSpecs.map((s) => (
                <option key={s.id} value={s.name}>
                  {s.name} ({s.nominal})
                </option>
              ))}
            </select>
          </div>
        </section>

        {/* Выбор МСК */}
        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex-1 flex flex-col min-h-[260px]">
          <div className="flex items-center justify-between border-b border-[#333] pb-1 mb-2">
            <span className="text-xs font-semibold text-[#e2e2e2]">Выбор МСК</span>
            <span className="text-[11px] font-mono-tech text-[#87cefa]">
              выбрано: {selectedMsks.length}
            </span>
          </div>

          <input
            type="text"
            value={mskSearch}
            onChange={(e) => setMskSearch(e.target.value)}
            placeholder="Поиск МСК..."
            className="w-full bg-[#1a1a1a] border border-[#444] rounded px-2 py-1 text-xs text-[#e0e0e0] mb-2"
          />

          <div className="flex items-center gap-3 text-[11px] mb-2">
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="radio"
                checked={mskViewMode === 'all'}
                onChange={() => setMskViewMode('all')}
              />
              <span>Список МСК</span>
            </label>
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="radio"
                checked={mskViewMode === 'added'}
                onChange={() => setMskViewMode('added')}
              />
              <span>Добавленные</span>
            </label>
          </div>

          <div className="flex items-center gap-1.5 mb-2 text-[11px]">
            <span className="text-[#9e9e9e]">Последние N:</span>
            <input
              type="number"
              min={1}
              max={50}
              value={lastN}
              onChange={(e) => setLastN(Math.max(1, Number(e.target.value) || 1))}
              className="w-12 bg-[#1a1a1a] border border-[#444] rounded px-1.5 py-0.5 text-xs font-mono-tech text-center"
            />
            <button
              type="button"
              onClick={() => {
                const picked = visibleMsks.slice(0, lastN).map((m) => m.msk);
                setSelectedMsks(picked);
                onLog('Statistik', `Выбраны последние ${picked.length} МСК для ${selectedSpecName}`);
              }}
              className="px-2 py-0.5 bg-[#87cefa]/20 hover:bg-[#87cefa]/30 border border-[#87cefa]/40 text-[#bce3fc] rounded cursor-pointer"
            >
              Выбрать
            </button>
            <button
              type="button"
              onClick={() => setSelectedMsks([])}
              className="px-2 py-0.5 bg-[#333] hover:bg-[#404040] border border-[#4a4a4a] text-[#ccc] rounded cursor-pointer"
            >
              Снять все
            </button>
          </div>

          <div className="flex-1 overflow-y-auto border border-[#333] bg-[#191919] rounded divide-y divide-[#282828]">
            {visibleMsks.length === 0 ? (
              <div className="p-3 text-xs text-[#777] text-center">МСК не найдены</div>
            ) : (
              visibleMsks.map((m) => {
                const checked = selectedMsks.includes(m.msk);
                return (
                  <button
                    key={m.msk}
                    type="button"
                    onClick={() => toggleMsk(m.msk)}
                    className={`w-full px-2.5 py-1.5 text-left text-xs flex items-center justify-between transition-colors cursor-pointer ${
                      checked ? 'bg-[#29435c] text-white' : 'hover:bg-[#232323] text-[#c8c8c8]'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      {checked ? (
                        <CheckSquare className="w-3.5 h-3.5 text-[#87cefa]" />
                      ) : (
                        <Square className="w-3.5 h-3.5 text-[#666]" />
                      )}
                      <span className="font-mono-tech font-medium">{m.msk}</span>
                    </div>
                    <span className="text-[11px] font-mono-tech text-[#8f8f8f]">
                      {m.date} · {m.count} шт
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </section>
      </div>

      {/* MIDDLE + RIGHT: Фильтр + График KDE + Таблица результатов */}
      <div className="lg:col-span-9 flex flex-col gap-2.5 min-h-0">
        {/* Top Row: Фильтр и Нормы (Middle) + График распределения (Right) */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-2.5">
          {/* Фильтр */}
          <section className="xl:col-span-5 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 space-y-2.5">
            <div className="flex items-center justify-between border-b border-[#333] pb-1">
              <span className="text-xs font-semibold text-[#e2e2e2] flex items-center gap-1.5">
                <Filter className="w-3.5 h-3.5 text-[#87cefa]" /> Фильтр и нормы
              </span>
              <span className="text-[11px] text-[#9e9e9e]">{currentSpec?.tu}</span>
            </div>

            <div>
              <div className="text-[11px] text-[#9e9e9e] mb-1">Слоты измерений</div>
              <div className="flex flex-wrap gap-1.5">
                {MEASURE_SLOTS.map((slot) => {
                  const active = !!enabledSlots[slot.id];
                  return (
                    <button
                      key={slot.id}
                      type="button"
                      onClick={() =>
                        setEnabledSlots((prev) => ({ ...prev, [slot.id]: !prev[slot.id] }))
                      }
                      className={`px-2 py-1 text-[11px] rounded border cursor-pointer transition-colors ${
                        active
                          ? 'bg-[#2c4b68] border-[#5285b5] text-white'
                          : 'bg-[#282828] border-[#3c3c3c] text-[#9a9a9a] hover:bg-[#323232]'
                      }`}
                    >
                      {slot.name}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
                  Параметр анализа
                </label>
                <select
                  value={paramKey}
                  onChange={(e) => setParamKey(e.target.value as ParameterKey)}
                  className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs text-white"
                >
                  {PARAM_OPTIONS.map((p) => (
                    <option key={p.key} value={p.key}>{p.label}</option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col justify-end gap-1 text-[11px]">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={clearAnomalies}
                    onChange={(e) => setClearAnomalies(e.target.checked)}
                  />
                  <span>Удалить аномальные (1.5×IQR)</span>
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={withoutCapMode}
                    onChange={(e) => setWithoutCapMode(e.target.checked)}
                  />
                  <span>Без ёмкости (FL ← Fr)</span>
                </label>
              </div>
            </div>

            {/* Таблица норм спецификации */}
            <div>
              <div className="text-[11px] text-[#9e9e9e] mb-1">
                Нормы спецификации «{currentSpec?.name}»
              </div>
              <div className="max-h-36 overflow-y-auto border border-[#333] rounded">
                <table className="w-full text-[11px] font-mono-tech">
                  <thead className="bg-[#292929] text-[#b5b5b5] sticky top-0">
                    <tr>
                      <th className="text-left px-2 py-1">Параметр</th>
                      <th className="text-right px-2 py-1">Норма снизу</th>
                      <th className="text-right px-2 py-1">Норма сверху</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#2b2b2b] bg-[#1a1a1a]">
                    {currentSpec &&
                      Object.entries(currentSpec.norms)
                        .filter(([, v]) => v.use)
                        .map(([k, v]) => (
                          <tr
                            key={k}
                            onClick={() => {
                              if (PARAM_OPTIONS.some((o) => o.key === k)) {
                                setParamKey(k as ParameterKey);
                              }
                            }}
                            className={`cursor-pointer hover:bg-[#252525] ${
                              k === paramKey ? 'bg-[#283c4f] text-white' : ''
                            }`}
                          >
                            <td className="px-2 py-0.5">{k}</td>
                            <td className="px-2 py-0.5 text-right">{v.min ?? '—'}</td>
                            <td className="px-2 py-0.5 text-right">{v.max ?? '—'}</td>
                          </tr>
                        ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          {/* График распределения (KDE) */}
          <section className="xl:col-span-7 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col">
            <ChartSvg
              title={`Распределение плотности вероятности (KDE) — ${paramMeta.label}`}
              xLabel={`${paramMeta.key}, ${paramMeta.unit}`}
              yLabel="Плотность PDF"
              series={chartSeries}
              vMarkers={vMarkers}
              height={280}
              emptyText="Выберите хотя бы одну МСК и слот с ≥2 измерениями"
            />
          </section>
        </div>

        {/* Bottom Row: Таблица результатов */}
        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex-1 flex flex-col min-h-[210px]">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-2 mb-2 border-b border-[#333]">
            <div className="flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-[#38bd71]" />
              <span className="text-xs font-semibold text-[#e2e2e2]">Результаты статистики</span>
              <div className="flex rounded overflow-hidden border border-[#444] ml-2">
                <button
                  type="button"
                  onClick={() => setResultMode('slots')}
                  className={`px-2.5 py-0.5 text-[11px] cursor-pointer ${
                    resultMode === 'slots'
                      ? 'bg-[#365b7d] text-white'
                      : 'bg-[#282828] text-[#aaa] hover:bg-[#323232]'
                  }`}
                >
                  По слотам
                </button>
                <button
                  type="button"
                  onClick={() => setResultMode('msk')}
                  className={`px-2.5 py-0.5 text-[11px] cursor-pointer ${
                    resultMode === 'msk'
                      ? 'bg-[#365b7d] text-white'
                      : 'bg-[#282828] text-[#aaa] hover:bg-[#323232]'
                  }`}
                >
                  По МСК
                </button>
              </div>
              {resultMode === 'msk' && (
                <select
                  value={mskDetailSlotId}
                  onChange={(e) => setMskDetailSlotId(Number(e.target.value))}
                  className="bg-[#2a2a2a] border border-[#444] rounded px-2 py-0.5 text-[11px] text-[#e0e0e0]"
                >
                  {MEASURE_SLOTS.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              )}
            </div>

            <button
              type="button"
              onClick={exportCsv}
              className="flex items-center gap-1.5 px-2.5 py-1 bg-[#38bd71]/20 hover:bg-[#38bd71]/30 border border-[#38bd71]/40 text-[#9cf2be] text-xs rounded cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Экспорт CSV</span>
            </button>
          </div>

          <div className="flex-1 overflow-auto border border-[#333] rounded">
            <table className="w-full text-xs font-mono-tech border-collapse">
              <thead className="bg-[#2a2a2a] text-[#c8c8c8] sticky top-0">
                <tr>
                  <th className="text-left px-2 py-1.5 border-b border-[#3a3a3a]">##</th>
                  <th className="text-left px-2 py-1.5 border-b border-[#3a3a3a]">
                    {resultMode === 'slots' ? 'Замер (слот)' : 'МСК'}
                  </th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Макс</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Мин</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Среднее</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Медиана</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">СКО</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Нижн. гр.</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Верхн. гр.</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Аномальных</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Вне нормы</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Всего</th>
                  <th className="text-right px-2 py-1.5 border-b border-[#3a3a3a]">Выход годных</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#292929] bg-[#181818]">
                {(resultMode === 'slots' ? slotResults : mskResults).map((row, idx) => {
                  const label = 'slot' in row ? row.slot.name : row.msk;
                  const s = row.stats;
                  const yieldGood = s.yieldPct >= 90;
                  return (
                    <tr key={label} className="hover:bg-[#222222]">
                      <td className="px-2 py-1.5 text-[#888]">{idx + 1}</td>
                      <td className="px-2 py-1.5 font-sans font-medium flex items-center gap-2">
                        <span
                          className="w-2.5 h-2.5 rounded-xs inline-block shrink-0"
                          style={{ backgroundColor: row.color }}
                        />
                        <span>{label}</span>
                      </td>
                      <td className="px-2 py-1.5 text-right">{s.max.toFixed(2)}</td>
                      <td className="px-2 py-1.5 text-right">{s.min.toFixed(2)}</td>
                      <td className="px-2 py-1.5 text-right">{s.mean.toFixed(2)}</td>
                      <td className="px-2 py-1.5 text-right">{s.median.toFixed(2)}</td>
                      <td className="px-2 py-1.5 text-right">{s.std.toFixed(2)}</td>
                      <td className="px-2 py-1.5 text-right text-[#9e9e9e]">
                        {s.lowerBound !== null ? s.lowerBound.toFixed(2) : '—'}
                      </td>
                      <td className="px-2 py-1.5 text-right text-[#9e9e9e]">
                        {s.upperBound !== null ? s.upperBound.toFixed(2) : '—'}
                      </td>
                      <td className="px-2 py-1.5 text-right text-[#f0c05a]">{s.anomalCount}</td>
                      <td className="px-2 py-1.5 text-right text-[#ff7878]">{s.badCount}</td>
                      <td className="px-2 py-1.5 text-right">{s.total}</td>
                      <td
                        className={`px-2 py-1.5 text-right font-semibold ${
                          s.total === 0
                            ? 'text-[#777]'
                            : yieldGood
                            ? 'text-[#38bd71]'
                            : 'text-[#f0a848]'
                        }`}
                      >
                        {s.yieldPct.toFixed(1)}%
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
};
