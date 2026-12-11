import React, { useEffect, useMemo, useState } from 'react';
import { Activity, Cpu, Thermometer, Sliders, Play, Square } from 'lucide-react';
import { ModuleId, ResonatorRecord, Specification, TempProfile } from '../types/morion';
import { TEMP_PROFILES } from '../data/mockDatabase';
import { calcMonotonicityPpm, calcOutliers, toPpm } from '../utils/mathEngine';
import { ChartSvg } from '../components/ChartSvg';

interface MeasurementsViewProps {
  mode: Extract<
    ModuleId,
    'measure_elec' | 'freq_measure' | 'rt_stand' | 'virtual_measure' | 'temp_profiles'
  >;
  records: ResonatorRecord[];
  specs: Specification[];
  onAddVirtualBatch: (newRecords: ResonatorRecord[]) => void;
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

export const MeasurementsView: React.FC<MeasurementsViewProps> = ({
  mode,
  records,
  specs,
  onAddVirtualBatch,
  onLog,
}) => {
  // === 1. Frequency Measure (Ч3-85/6) ===
  const [nominalHz, setNominalHz] = useState<number>(10_000_000);
  const [freqRunning, setFreqRunning] = useState<boolean>(false);
  const [freqSamples, setFreqSamples] = useState<number[]>(() => {
    const base = 10_000_000;
    return Array.from({ length: 40 }, (_, i) => {
      const drift = -45 * Math.exp(-i / 14) + Math.sin(i / 4) * 0.6;
      const glitch = i === 23 ? 1.8 : 0;
      return base + ((drift + glitch) * base) / 1e6;
    });
  });

  useEffect(() => {
    if (!freqRunning) return;
    const timer = setInterval(() => {
      setFreqSamples((prev) => {
        const i = prev.length;
        const drift = -45 * Math.exp(-i / 18) + (Math.random() - 0.5) * 0.45;
        const nextHz = nominalHz + (drift * nominalHz) / 1e6;
        return [...prev.slice(-119), nextHz];
      });
    }, 350);
    return () => clearInterval(timer);
  }, [freqRunning, nominalHz]);

  const freqPpms = useMemo(
    () => freqSamples.map((f) => toPpm(f, nominalHz)),
    [freqSamples, nominalHz]
  );
  const freqMono = useMemo(
    () => calcMonotonicityPpm(freqSamples, nominalHz, 15, 2),
    [freqSamples, nominalHz]
  );
  const freqOutlier = useMemo(
    () => calcOutliers(freqSamples, nominalHz, 1.0, 15, 2),
    [freqSamples, nominalHz]
  );

  // === 2. Virtual Measure (Virtual_Measure/virtual_settings.json) ===
  const [virtSpc, setVirtSpc] = useState<string>(specs[0]?.name ?? 'Etalon');
  const [virtMsk, setVirtMsk] = useState<string>('VIRT-2026-01*');
  const [virtCount, setVirtCount] = useState<number>(16);
  const [maxDeltaPct, setMaxDeltaPct] = useState<number>(0.8);
  const [preserveStatus, setPreserveStatus] = useState<boolean>(true);

  const runVirtualMeasure = () => {
    const template = records.filter((r) => r.spc === virtSpc);
    if (template.length === 0) return;
    const nextIdBase = Math.max(0, ...records.map((r) => r.id)) + 1;
    const mid = Math.floor(280000 + Math.random() * 10000);
    const out: ResonatorRecord[] = [];
    for (let i = 0; i < virtCount; i++) {
      const src = template[i % template.length];
      const factor = () => 1 + ((Math.random() * 2 - 1) * maxDeltaPct) / 100;
      const fr = Number((src.Fr * factor()).toFixed(3));
      const rVal = Number((src.R * factor()).toFixed(3));
      const status = preserveStatus ? src.status : Math.abs(fr) > 10 ? 'Брак' : 'Годен';
      out.push({
        ...src,
        id: nextIdBase + i,
        measureId: mid,
        source: 'Временная',
        msk: virtMsk,
        date: new Date().toLocaleDateString('ru-RU'),
        nRaw: `${virtMsk.replace('*', '')}-${String(i + 1).padStart(3, '0')}`,
        position: i + 1,
        Fr: fr,
        R: rVal,
        C0: Number((src.C0 * factor()).toFixed(3)),
        Q: Number((src.Q * factor()).toFixed(1)),
        status,
      });
    }
    onAddVirtualBatch(out);
    onLog(
      'Virtual_Measure',
      `Сгенерирован виртуальный замер ${virtMsk} (${out.length} шт., разброс ±${maxDeltaPct}%)`,
      'success'
    );
  };

  // === 3. Temp Profiles ===
  const [profiles] = useState<TempProfile[]>(TEMP_PROFILES);

  if (mode === 'freq_measure') {
    const latestHz = freqSamples[freqSamples.length - 1] ?? nominalHz;
    const latestPpm = freqPpms[freqPpms.length - 1] ?? 0;
    return (
      <div className="p-2.5 grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full">
        <aside className="lg:col-span-4 bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-3 text-xs">
          <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
            <span className="font-semibold text-white flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-[#7fffd4]" /> Частотомер Ч3-85/6
            </span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#333] text-[#f0c05a]">
              Симуляция VISA/COM
            </span>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
              Номинальная частота, Гц
            </label>
            <input
              type="number"
              value={nominalHz}
              onChange={(e) => setNominalHz(Number(e.target.value) || 10_000_000)}
              className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
            />
          </div>

          <div className="bg-[#141414] border border-[#333] rounded p-3 font-mono-tech space-y-1">
            <div className="text-[11px] text-[#888]">Текущая частота:</div>
            <div className="text-xl font-bold text-[#7fffd4]">
              {latestHz.toFixed(3)} Гц
            </div>
            <div className="text-xs text-[#87cefa]">
              Отклонение: {latestPpm >= 0 ? '+' : ''}{latestPpm.toFixed(3)} ppm
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 font-mono-tech">
            <div className="bg-[#181818] border border-[#333] rounded p-2">
              <div className="text-[10px] text-[#888]">Монотонность</div>
              <div className="text-sm font-semibold text-white">{freqMono.toFixed(3)} ppm</div>
            </div>
            <div className="bg-[#181818] border border-[#333] rounded p-2">
              <div className="text-[10px] text-[#888]">Макс. выброс (&gt;1 ppm)</div>
              <div className="text-sm font-semibold text-[#f0c05a]">
                {freqOutlier.toFixed(3)} ppm
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setFreqRunning((r) => !r);
              onLog(
                'FrequencyMeasure',
                freqRunning ? 'Опрос Ч3-85/6 остановлен' : 'Запущен непрерывный опрос Ч3-85/6',
                'info'
              );
            }}
            className={`w-full py-2 rounded border text-xs font-medium flex items-center justify-center gap-1.5 cursor-pointer ${
              freqRunning
                ? 'bg-[#ff0000]/25 border-[#ff0000]/50 text-[#ffc0c0]'
                : 'bg-[#38bd71]/25 border-[#38bd71]/50 text-[#aef5cb]'
            }`}
          >
            {freqRunning ? <Square className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            <span>{freqRunning ? 'Остановить измерение' : 'Старт измерения'}</span>
          </button>
        </aside>

        <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-2.5">
          <ChartSvg
            title="Кривая выбега частоты Ч3-85/6 (ppm относительно номинала)"
            xLabel="Номер отсчёта"
            yLabel="ΔF, ppm"
            series={[
              {
                id: 'ch3',
                label: 'ΔF (ppm)',
                color: '#7fffd4',
                points: freqPpms.map((y, x) => ({ x, y })),
                mode: 'line+scatter',
              },
            ]}
            height={380}
          />
        </section>
      </div>
    );
  }

  if (mode === 'rt_stand') {
    const rtSpec = specs.find((s) => s.rtParams) ?? specs[0];
    return (
      <div className="p-2.5 grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full">
        <section className="lg:col-span-5 bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-3">
          <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
            <span className="text-xs font-semibold text-white flex items-center gap-1.5">
              <Cpu className="w-4 h-4 text-[#87cefa]" /> Стенд измерения параметров РТ
            </span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#333] text-[#f0c05a]">
              Обзор-304 / DM858 (Демо)
            </span>
          </div>
          <img
            src="/assets/RT_Resonator_View.png"
            alt="Схема стенда РТ"
            className="w-full rounded border border-[#383838] bg-[#141414] object-contain max-h-64"
          />
          <div className="grid grid-cols-2 gap-2 text-xs font-mono-tech">
            <div className="bg-[#181818] border border-[#333] p-2 rounded">
              <div className="text-[10px] text-[#888]">Ток разогрева Imax</div>
              <div className="text-sm text-white">{rtSpec.rtParams?.iMax ?? 420} мА</div>
            </div>
            <div className="bg-[#181818] border border-[#333] p-2 rounded">
              <div className="text-[10px] text-[#888]">Ток установившийся Iust</div>
              <div className="text-sm text-[#38bd71]">{rtSpec.rtParams?.iUst ?? 145} мА</div>
            </div>
            <div className="bg-[#181818] border border-[#333] p-2 rounded">
              <div className="text-[10px] text-[#888]">Uust (термодатчик)</div>
              <div className="text-sm text-white">{rtSpec.rtParams?.uUst1 ?? 12.0} В</div>
            </div>
            <div className="bg-[#181818] border border-[#333] p-2 rounded">
              <div className="text-[10px] text-[#888]">Уход ΔF за 10 мин</div>
              <div className="text-sm text-[#87cefa]">{rtSpec.rtParams?.dfTime1Ppm ?? 0.08} ppm</div>
            </div>
          </div>
        </section>

        <section className="lg:col-span-7 bg-[#212121] border border-[#3a3a3a] rounded p-3">
          <ChartSvg
            title="Переходная характеристика разогрева РТ (ΔF и ток потребления)"
            xLabel="Время, мин"
            yLabel="ΔF, ppm"
            series={[
              {
                id: 'rt-df',
                label: 'ΔF(t), ppm',
                color: '#87cefa',
                points: Array.from({ length: 30 }, (_, t) => ({
                  x: t,
                  y: Number((18 * Math.exp(-t / 4.5) - 0.15).toFixed(3)),
                })),
                mode: 'line+scatter',
              },
            ]}
            height={360}
          />
        </section>
      </div>
    );
  }

  if (mode === 'virtual_measure') {
    return (
      <div className="p-2.5 max-w-3xl mx-auto">
        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-4 space-y-4 text-xs">
          <div className="flex items-center justify-between border-b border-[#333] pb-2">
            <span className="text-sm font-semibold text-white flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#cc99ff]" /> Виртуальный замер (синтез выборки)
            </span>
            <span className="text-[11px] text-[#9e9e9e]">
              Параметры по умолчанию из virtual_settings.json
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[#9e9e9e] mb-1">Базовая спецификация</label>
              <select
                value={virtSpc}
                onChange={(e) => setVirtSpc(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2.5 py-1.5"
              >
                {specs.filter((s) => !s.deleted).map((s) => (
                  <option key={s.id} value={s.name}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[#9e9e9e] mb-1">Имя новой МСК</label>
              <input
                type="text"
                value={virtMsk}
                onChange={(e) => setVirtMsk(e.target.value)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-[#9e9e9e] mb-1">Количество резонаторов</label>
              <input
                type="number"
                min={1}
                max={100}
                value={virtCount}
                onChange={(e) => setVirtCount(Number(e.target.value) || 10)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-[#9e9e9e] mb-1">Макс. вариация (%)</label>
              <input
                type="number"
                step="0.1"
                value={maxDeltaPct}
                onChange={(e) => setMaxDeltaPct(Number(e.target.value))}
                className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={preserveStatus}
              onChange={(e) => setPreserveStatus(e.target.checked)}
            />
            <span>Сохранять статус годности (preserve_status)</span>
          </label>

          <button
            type="button"
            onClick={runVirtualMeasure}
            className="px-4 py-2 bg-[#cc99ff]/25 hover:bg-[#cc99ff]/35 border border-[#cc99ff]/50 text-[#eedbff] rounded font-medium cursor-pointer"
          >
            Сформировать виртуальный замер и добавить в БД
          </button>
        </section>
      </div>
    );
  }

  if (mode === 'temp_profiles') {
    return (
      <div className="p-2.5 max-w-4xl mx-auto">
        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-3">
          <div className="text-xs font-semibold text-white border-b border-[#333] pb-1.5 flex items-center gap-2">
            <Thermometer className="w-4 h-4 text-[#87cefa]" /> Температурные таблицы ПСИ
          </div>
          <div className="space-y-2.5">
            {profiles.map((p) => (
              <div
                key={p.name}
                className="bg-[#181818] border border-[#333] rounded p-3 space-y-1.5 text-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#87cefa]">{p.name}</span>
                  <span className="font-mono-tech text-[11px] text-[#888]">
                    точек: {p.points.length}
                  </span>
                </div>
                <div className="text-[#aaa]">{p.description}</div>
                <div className="font-mono-tech text-[11px] text-[#ccc] bg-[#121212] p-2 rounded border border-[#2a2a2a]">
                  {p.points.map((t) => `${t}°C`).join(' → ')}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    );
  }

  // Default: measure_elec (KH7700 / TCH2200 / Saunders batch analyzer)
  const uniqueMeasures = Array.from(
    new Map(
      records.map((r) => [
        r.measureId,
        {
          measureId: r.measureId,
          spc: r.spc,
          msk: r.msk,
          date: r.date,
          slotName: r.slotName,
        },
      ])
    ).values()
  );

  return (
    <div className="p-2.5 space-y-2.5">
      <section className="bg-[#212121] border border-[#3a3a3a] rounded p-3">
        <div className="flex items-center justify-between border-b border-[#333] pb-2 mb-2">
          <span className="text-xs font-semibold text-white">
            Измерения электрических параметров (KH7700 / TCH2200 / Saunders)
          </span>
          <span className="text-[11px] text-[#9e9e9e]">
            Загруженные файлы и сессии замеров ({uniqueMeasures.length})
          </span>
        </div>
        <table className="w-full text-xs font-mono-tech border-collapse">
          <thead className="bg-[#2a2a2a] text-[#ccc]">
            <tr>
              <th className="px-2 py-1.5 text-left">Measure_ID</th>
              <th className="px-2 py-1.5 text-left">Установка</th>
              <th className="px-2 py-1.5 text-left">Спецификация</th>
              <th className="px-2 py-1.5 text-left">МСК</th>
              <th className="px-2 py-1.5 text-left">Этап</th>
              <th className="px-2 py-1.5 text-left">Дата</th>
              <th className="px-2 py-1.5 text-right">Годных / Всего</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#282828] bg-[#181818]">
            {uniqueMeasures.map((m, idx) => {
              const rows = records.filter((r) => r.measureId === m.measureId);
              const pass = rows.filter((r) => r.status === 'Годен').length;
              const machine = idx % 3 === 0 ? 'KH7700' : idx % 3 === 1 ? 'TCH2200' : 'Saunders 250B';
              return (
                <tr key={m.measureId} className="hover:bg-[#222]">
                  <td className="px-2 py-1.5 text-[#87cefa]">{m.measureId}</td>
                  <td className="px-2 py-1.5 font-sans">{machine}</td>
                  <td className="px-2 py-1.5 font-sans">{m.spc}</td>
                  <td className="px-2 py-1.5">{m.msk}</td>
                  <td className="px-2 py-1.5 font-sans">{m.slotName}</td>
                  <td className="px-2 py-1.5 text-[#999]">{m.date}</td>
                  <td className="px-2 py-1.5 text-right text-[#38bd71]">
                    {pass} / {rows.length}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
    </div>
  );
};
