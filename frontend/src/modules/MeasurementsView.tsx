import React, { useEffect, useMemo, useState } from 'react';
import { Activity, Cpu, Thermometer, Sliders, Play, Square, RefreshCw } from 'lucide-react';
import { ModuleId, Specification } from '../types/morion';
import { measureApi } from '../api/measure';
import {
  ElecSession,
  FreqAnalyzeResult,
  RtRunResult,
  TempCorrectResult,
  TempProfileDto,
  VirtualSettings,
} from '../api/measure';
import { TchxResonator } from '../api/tchx';
import { ChartSvg, ChartSeries } from '../components/ChartSvg';

interface MeasurementsViewProps {
  mode: Extract<
    ModuleId,
    'measure_elec' | 'freq_measure' | 'rt_stand' | 'virtual_measure' | 'temp_profiles'
  >;
  specs: Specification[];
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

const fmt = (v: number | null | undefined, digits = 3): string =>
  v === null || v === undefined || !Number.isFinite(v) ? '—' : v.toFixed(digits);

// ===========================================================================
// Вкладка Ч3-85/6 — расчёт на backend (to_ppm, невязки, монотонность, выбросы)
// ===========================================================================

const FreqMeasureTab: React.FC<{ onLog: MeasurementsViewProps['onLog'] }> = ({ onLog }) => {
  const [nominalHz, setNominalHz] = useState<number>(10_000_000);
  const [thresholdPpm, setThresholdPpm] = useState<number>(1.0);
  const [running, setRunning] = useState<boolean>(false);
  const [result, setResult] = useState<FreqAnalyzeResult | null>(null);

  const runMeasure = async () => {
    setRunning(true);
    try {
      // симуляция опроса прибора (веб-версия без VISA/COM — режим интерактивной симуляции)
      const sim = await measureApi.freqSimulate({ nominalHz, count: 40, seed: null });
      const data = await measureApi.freqAnalyze({
        samples: sim.samples,
        nominalHz,
        thresholdPpm,
      });
      setResult(data);
      onLog(
        'FrequencyMeasure',
        `Замер Ч3-85/6: ${data.count} отсчётов, монотонность ${fmt(data.monotonicityPpm)} ppm, ` +
          `выбросов (> ${thresholdPpm} ppm): ${data.outlierCount}`,
        data.outlierCount > 0 ? 'warn' : 'success'
      );
    } catch (e) {
      onLog('FrequencyMeasure', (e as Error).message, 'error');
    } finally {
      setRunning(false);
    }
  };

  const series: ChartSeries[] = result
    ? [
        {
          id: 'ch3-ppm',
          label: 'ΔF, ppm',
          color: '#7fffd4',
          points: result.ppm.map((y, x) => ({ x, y })),
          mode: 'line+scatter',
        },
      ]
    : [];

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
          <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Номинальная частота, Гц</label>
          <input
            type="number"
            value={nominalHz}
            onChange={(e) => setNominalHz(Number(e.target.value) || 10_000_000)}
            className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
          />
        </div>
        <div>
          <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Порог выброса, ppm</label>
          <input
            type="number"
            step="0.1"
            value={thresholdPpm}
            onChange={(e) => setThresholdPpm(Number(e.target.value) || 1.0)}
            className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
          />
        </div>

        <div className="bg-[#141414] border border-[#333] rounded p-3 font-mono-tech space-y-1">
          <div className="text-[11px] text-[#888]">Текущая частота:</div>
          <div className="text-xl font-bold text-[#7fffd4]">
            {result ? `${result.latestHz.toFixed(3)} Гц` : '—'}
          </div>
          <div className="text-xs text-[#87cefa]">
            Отклонение:{' '}
            {result ? `${result.latestPpm >= 0 ? '+' : ''}${result.latestPpm.toFixed(3)} ppm` : '—'}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 font-mono-tech">
          <div className="bg-[#181818] border border-[#333] rounded p-2">
            <div className="text-[10px] text-[#888]">Монотонность</div>
            <div className="text-sm font-semibold text-white">
              {result ? `${result.monotonicityPpm.toFixed(3)} ppm` : '—'}
            </div>
          </div>
          <div className="bg-[#181818] border border-[#333] rounded p-2">
            <div className="text-[10px] text-[#888]">Выбросов &gt; порога</div>
            <div
              className={`text-sm font-semibold ${result && result.outlierCount > 0 ? 'text-[#f0c05a]' : 'text-white'}`}
            >
              {result ? result.outlierCount : '—'}
            </div>
          </div>
        </div>

        {result && (
          <div className="bg-[#181818] border border-[#333] rounded p-2 text-[11px] space-y-0.5">
            <div className="text-[#888] mb-1">Приёмка (FrequencyMeasure/config.py):</div>
            <div className={result.acceptance.inPpmRange ? 'text-[#38bd71]' : 'text-[#ff7878]'}>
              • ΔF в ±100 ppm: {result.acceptance.inPpmRange ? 'да' : 'нет'}
            </div>
            <div className={result.acceptance.monotonicityOk ? 'text-[#38bd71]' : 'text-[#ff7878]'}>
              • Монотонность ≤ 50 ppm: {result.acceptance.monotonicityOk ? 'да' : 'нет'}
            </div>
            <div className={result.acceptance.outliersOk ? 'text-[#38bd71]' : 'text-[#ff7878]'}>
              • Без выбросов: {result.acceptance.outliersOk ? 'да' : 'нет'}
            </div>
            <div className={result.acceptance.passed ? 'text-[#38bd71] font-semibold' : 'text-[#ff7878] font-semibold'}>
              Итог: {result.acceptance.passed ? 'ПРОШЁЛ' : 'НЕ ПРОШЁЛ'}
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={runMeasure}
          disabled={running}
          className="w-full py-2 rounded border text-xs font-medium flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60 bg-[#38bd71]/25 border-[#38bd71]/50 text-[#aef5cb] hover:bg-[#38bd71]/35"
        >
          {running ? <Square className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
          <span>{running ? 'Опрос прибора…' : 'Старт измерения'}</span>
        </button>
      </aside>

      <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 space-y-2.5 overflow-auto">
        <ChartSvg
          title="Кривая выбега частоты Ч3-85/6 (ppm относительно номинала)"
          xLabel="Номер отсчёта"
          yLabel="ΔF, ppm"
          series={series}
          height={300}
        />
        {result && (
          <div className="border border-[#333] rounded overflow-auto max-h-64">
            <table className="w-full text-[11px] font-mono-tech border-collapse">
              <thead className="bg-[#2a2a2a] text-[#ccc] sticky top-0">
                <tr>
                  <th className="px-2 py-1 text-left">№</th>
                  <th className="px-2 py-1 text-right">Частота, Гц</th>
                  <th className="px-2 py-1 text-right">ΔF, ppm</th>
                  <th className="px-2 py-1 text-right">Невязка, ppm</th>
                  <th className="px-2 py-1 text-center">Выброс</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#252525] bg-[#181818]">
                {result.table.map((r) => (
                  <tr key={r.index} className={r.outlier ? 'bg-[#3a2a1a]' : 'hover:bg-[#222]'}>
                    <td className="px-2 py-0.5 text-[#87cefa]">{r.index}</td>
                    <td className="px-2 py-0.5 text-right">{r.freqHz.toFixed(3)}</td>
                    <td className="px-2 py-0.5 text-right">{r.ppm.toFixed(3)}</td>
                    <td className="px-2 py-0.5 text-right">{r.residualPpm.toFixed(4)}</td>
                    <td className="px-2 py-0.5 text-center">
                      {r.outlier ? <span className="text-[#f0c05a]">⚠ {r.residualPpm.toFixed(2)}</span> : ''}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};

// ===========================================================================
// Вкладка стенда РТ — параметры из спецификации, ход замера на backend
// ===========================================================================

const RtStandTab: React.FC<{
  specs: Specification[];
  onLog: MeasurementsViewProps['onLog'];
}> = ({ specs, onLog }) => {
  const [specName, setSpecName] = useState<string>(specs[0]?.name ?? '');
  const [run, setRun] = useState<RtRunResult | null>(null);
  const [busy, setBusy] = useState(false);
  const rtSpecs = specs.filter((s) => !s.deleted);

  const runMeasure = async () => {
    if (!specName) return;
    setBusy(true);
    try {
      const data = await measureApi.rtRun({ spec: specName, durationMin: 30, stepMin: 0.5 });
      setRun(data);
      onLog(
        'RT',
        `Прогон стенда РТ (${data.spec}): установление к ${data.stableMin ?? '—'} мин, ` +
          `Imax ${data.params.iMax} → Iуст ${data.params.iUst} мА`,
        'success'
      );
    } catch (e) {
      onLog('RT', (e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const p = run?.params;
  const dfSeries: ChartSeries[] = run
    ? [
        {
          id: 'rt-df',
          label: 'ΔF(t), ppm',
          color: '#87cefa',
          points: run.points.map((pt) => ({ x: pt.t, y: pt.dfPpm })),
          mode: 'line+scatter',
        },
      ]
    : [];
  const iSeries: ChartSeries[] = run
    ? [
        {
          id: 'rt-i',
          label: 'I(t), мА',
          color: '#f0c05a',
          points: run.points.map((pt) => ({ x: pt.t, y: pt.iMa })),
          mode: 'line',
        },
        {
          id: 'rt-u',
          label: 'U(t), В',
          color: '#cc99ff',
          points: run.points.map((pt) => ({ x: pt.t, y: pt.uV })),
          mode: 'dashed',
        },
      ]
    : [];

  return (
    <div className="p-2.5 grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full">
      <section className="lg:col-span-5 bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-3 overflow-auto">
        <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
          <span className="text-xs font-semibold text-white flex items-center gap-1.5">
            <Cpu className="w-4 h-4 text-[#87cefa]" /> Стенд измерения параметров РТ
          </span>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#333] text-[#f0c05a]">
            Обзор-304 / DM858 (Симуляция)
          </span>
        </div>

        <div>
          <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Спецификация РТ</label>
          <select
            value={specName}
            onChange={(e) => setSpecName(e.target.value)}
            className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2.5 py-1.5 text-xs"
          >
            {rtSpecs.map((s) => (
              <option key={s.id} value={s.name}>
                {s.name} {s.rtParams ? '(РТ)' : '(без параметров РТ)'}
              </option>
            ))}
          </select>
        </div>

        <img
          src="/assets/RT_Resonator_View.png"
          alt="Схема стенда РТ"
          className="w-full rounded border border-[#383838] bg-[#141414] object-contain max-h-64"
        />

        <div className="grid grid-cols-2 gap-2 text-xs font-mono-tech">
          <div className="bg-[#181818] border border-[#333] p-2 rounded">
            <div className="text-[10px] text-[#888]">Ток разогрева Imax</div>
            <div className="text-sm text-white">{p ? `${p.iMax} мА` : '—'}</div>
          </div>
          <div className="bg-[#181818] border border-[#333] p-2 rounded">
            <div className="text-[10px] text-[#888]">Ток установившийся Iуст</div>
            <div className="text-sm text-[#38bd71]">{p ? `${p.iUst} мА` : '—'}</div>
          </div>
          <div className="bg-[#181818] border border-[#333] p-2 rounded">
            <div className="text-[10px] text-[#888]">Uуст (термодатчик)</div>
            <div className="text-sm text-white">{p ? `${p.uUst1} В` : '—'}</div>
          </div>
          <div className="bg-[#181818] border border-[#333] p-2 rounded">
            <div className="text-[10px] text-[#888]">Уход ΔF за 10 мин</div>
            <div className="text-sm text-[#87cefa]">{p ? `${p.dfTime1Ppm} ppm` : '—'}</div>
          </div>
        </div>

        {run?.stableMin != null && (
          <div className="text-[11px] text-[#9e9e9e]">
            Время установления (|dF/dt| &lt; 0.01 ppm/мин):{' '}
            <span className="text-[#38bd71] font-mono-tech">{run.stableMin} мин</span>
          </div>
        )}

        <button
          type="button"
          onClick={runMeasure}
          disabled={busy}
          className="w-full py-2 rounded border text-xs font-medium flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60 bg-[#87cefa]/20 border-[#87cefa]/50 text-[#d5ecfa] hover:bg-[#87cefa]/30"
        >
          <Play className="w-3.5 h-3.5" />
          <span>{busy ? 'Измерение…' : 'Запустить прогон стенда'}</span>
        </button>
      </section>

      <section className="lg:col-span-7 bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-2 overflow-auto">
        <ChartSvg
          title="Переходная характеристика ΔF(t) при разогреве РТ"
          xLabel="Время, мин"
          yLabel="ΔF, ppm"
          series={dfSeries}
          height={260}
        />
        <ChartSvg
          title="Ток потребления I(t) и термодатчик U(t)"
          xLabel="Время, мин"
          yLabel="I, мА / U, В"
          series={iSeries}
          height={240}
        />
      </section>
    </div>
  );
};

// ===========================================================================
// Вкладка виртуального замера — генерация партии на backend (порт Virtual_Measure)
// ===========================================================================

const VirtualMeasureTab: React.FC<{
  specs: Specification[];
  onLog: MeasurementsViewProps['onLog'];
}> = ({ specs, onLog }) => {
  const [settings, setSettings] = useState<VirtualSettings | null>(null);
  const [virtSpc, setVirtSpc] = useState<string>(specs[0]?.name ?? 'Etalon');
  const [virtMsk, setVirtMsk] = useState<string>('VIRT-2026-01');
  const [virtCount, setVirtCount] = useState<number>(16);
  const [maxDeltaPct, setMaxDeltaPct] = useState<number>(0.8);
  const [maxDeltaAbsolute, setMaxDeltaAbsolute] = useState<number>(0.15);
  const [useAbsolute, setUseAbsolute] = useState<boolean>(false);
  const [preserveStatus, setPreserveStatus] = useState<boolean>(true);
  const [busy, setBusy] = useState(false);
  const [lastResult, setLastResult] = useState<Awaited<ReturnType<typeof measureApi.virtualCreate>> | null>(null);

  useEffect(() => {
    measureApi
      .virtualSettings()
      .then((s) => {
        setSettings(s);
        setMaxDeltaPct(Number(s.variance.maxDeltaPercent.toPrecision(3)));
        setMaxDeltaAbsolute(Number(s.variance.maxDeltaAbsolute.toPrecision(3)));
        setUseAbsolute(s.variance.useAbsolute);
        setPreserveStatus(s.variance.preserveStatus);
        if (s.lastUsed.msk) setVirtMsk(s.lastUsed.msk);
      })
      .catch(() => undefined);
  }, []);

  const runVirtualMeasure = async () => {
    setBusy(true);
    try {
      const result = await measureApi.virtualCreate({
        spc: virtSpc,
        msk: virtMsk,
        count: virtCount,
        maxDeltaPercent: maxDeltaPct,
        maxDeltaAbsolute: maxDeltaAbsolute,
        useAbsolute,
        preserveStatus,
      });
      setLastResult(result);
      onLog(
        'Virtual_Measure',
        `Сгенерирован виртуальный замер ${result.msk} (${result.count} шт., годных ${result.stats.pass}): ` +
          `замер ID ${result.measureId}`,
        'success'
      );
    } catch (e) {
      onLog('Virtual_Measure', (e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-2.5 max-w-3xl mx-auto space-y-2.5">
      <section className="bg-[#212121] border border-[#3a3a3a] rounded p-4 space-y-4 text-xs">
        <div className="flex items-center justify-between border-b border-[#333] pb-2">
          <span className="text-sm font-semibold text-white flex items-center gap-2">
            <Sliders className="w-4 h-4 text-[#cc99ff]" /> Виртуальный замер (синтез выборки)
          </span>
          <span className="text-[11px] text-[#9e9e9e]">
            Параметры по умолчанию из virtual_settings.json
            {settings ? '' : ' (загрузка…)'}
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
              max={200}
              value={virtCount}
              onChange={(e) => setVirtCount(Number(e.target.value) || 10)}
              className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
            />
          </div>
          <div>
            <label className="block text-[#9e9e9e] mb-1">
              {useAbsolute ? 'Макс. вариация (абс.)' : 'Макс. вариация (%)'}
            </label>
            <input
              type="number"
              step="0.1"
              value={useAbsolute ? maxDeltaAbsolute : maxDeltaPct}
              onChange={(e) =>
                useAbsolute
                  ? setMaxDeltaAbsolute(Number(e.target.value))
                  : setMaxDeltaPct(Number(e.target.value))
              }
              className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={useAbsolute}
              onChange={(e) => setUseAbsolute(e.target.checked)}
            />
            <span>Абсолютная вариация вместо % (use_absolute)</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={preserveStatus}
              onChange={(e) => setPreserveStatus(e.target.checked)}
            />
            <span>Сохранять статус годности (preserve_status)</span>
          </label>
        </div>

        <button
          type="button"
          onClick={runVirtualMeasure}
          disabled={busy}
          className="px-4 py-2 bg-[#cc99ff]/25 hover:bg-[#cc99ff]/35 border border-[#cc99ff]/50 text-[#eedbff] rounded font-medium cursor-pointer disabled:opacity-60"
        >
          {busy ? 'Генерация…' : 'Сформировать виртуальный замер и добавить в БД'}
        </button>
      </section>

      {lastResult && (
        <section className="bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-2 text-xs">
          <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
            <span className="font-semibold text-white">
              Партия «{lastResult.msk}» — замер {lastResult.measureId}
            </span>
            <span className="text-[#38bd71]">
              годных {lastResult.stats.pass} / {lastResult.stats.total}
            </span>
          </div>
          <table className="w-full text-[11px] font-mono-tech border-collapse">
            <thead className="bg-[#2a2a2a] text-[#ccc]">
              <tr>
                <th className="px-2 py-1 text-left">N</th>
                <th className="px-2 py-1 text-right">Fr, ppm</th>
                <th className="px-2 py-1 text-right">R, Ом</th>
                <th className="px-2 py-1 text-right">Статус</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#282828] bg-[#181818]">
              {lastResult.resonators.map((r) => (
                <tr key={r.id} className="hover:bg-[#222]">
                  <td className="px-2 py-1 text-[#87cefa]">{r.n}</td>
                  <td className="px-2 py-1 text-right">{r.Fr.toFixed(3)}</td>
                  <td className="px-2 py-1 text-right">{r.R.toFixed(3)}</td>
                  <td className={`px-2 py-1 text-right ${r.status === 'Годен' ? 'text-[#38bd71]' : 'text-[#ff7878]'}`}>
                    {r.status}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="text-[10px] text-[#888]">
            Показаны первые {lastResult.resonators.length} из {lastResult.count}; строки записаны в psidata
            (Virtual_Data=1) с клонированными кривыми ТЧХ.
          </div>
        </section>
      )}
    </div>
  );
};

// ===========================================================================
// Вкладка температурных таблиц/профилей + коррекция выбросов (MAD)
// ===========================================================================

const TempProfilesTab: React.FC<{ onLog: MeasurementsViewProps['onLog'] }> = ({ onLog }) => {
  const [profiles, setProfiles] = useState<TempProfileDto[]>([]);
  const [resonators, setResonators] = useState<TchxResonator[]>([]);
  const [selId, setSelId] = useState<number | null>(null);
  const [param, setParam] = useState<string>('fPpm');
  const [correction, setCorrection] = useState<TempCorrectResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    measureApi
      .tempProfiles()
      .then((data) => setProfiles(data.profiles))
      .catch((e) => onLog('TempOutlier_Correction', (e as Error).message, 'error'));
    measureApi
      .resonators('', '', '')
      .then((data) => {
        const withCurves = data.resonators.filter((r) => r.msk !== '');
        setResonators(withCurves.slice(0, 400));
        if (withCurves.length > 0) setSelId(withCurves[0].id);
      })
      .catch((e) => onLog('TempOutlier_Correction', (e as Error).message, 'error'));
  }, [onLog]);

  const runCorrection = async () => {
    const row = resonators.find((r) => r.id === selId);
    if (!row) return;
    setBusy(true);
    try {
      const data = await measureApi.tempCorrect({
        measureId: row.measureId,
        n: row.nRaw,
        param,
      });
      setCorrection(data);
      onLog(
        'TempOutlier_Correction',
        `Коррекция ${row.nRaw} (${param}): выбросов ${data.outliers.length}, ` +
          `порог MAD ${data.threshold ? data.threshold.toFixed(3) : '—'}`,
        data.outliers.length > 0 ? 'warn' : 'success'
      );
    } catch (e) {
      onLog('TempOutlier_Correction', (e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const corrSeries: ChartSeries[] = correction
    ? [
        {
          id: 'temp-orig',
          label: 'Исходная',
          color: '#87cefa',
          points: correction.temps.map((t, i) => ({ x: t, y: correction.values[i] })),
          mode: 'line+scatter',
        },
        {
          id: 'temp-corr',
          label: 'После коррекции',
          color: '#f0c05a',
          points: correction.temps.map((t, i) => ({ x: t, y: correction.corrected[i] })),
          mode: 'dashed',
        },
      ]
    : [];

  return (
    <div className="p-2.5 max-w-5xl mx-auto space-y-2.5">
      <section className="bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-2.5">
        <div className="text-xs font-semibold text-white border-b border-[#333] pb-1.5 flex items-center gap-2">
          <Thermometer className="w-4 h-4 text-[#87cefa]" /> Температурные таблицы ПСИ (backend)
        </div>
        <div className="space-y-2.5">
          {profiles.map((p) => (
            <div key={p.id} className="bg-[#181818] border border-[#333] rounded p-3 space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#87cefa]">{p.name}</span>
                <span className="font-mono-tech text-[11px] text-[#888]">точек: {p.points.length}</span>
              </div>
              <div className="text-[#aaa]">{p.description}</div>
              <div className="font-mono-tech text-[11px] text-[#ccc] bg-[#121212] p-2 rounded border border-[#2a2a2a]">
                {p.points.map((t) => `${t}°C`).join(' → ')}
              </div>
            </div>
          ))}
          {profiles.length === 0 && (
            <div className="text-[11px] text-[#888]">Профили загружаются с сервера…</div>
          )}
        </div>
      </section>

      <section className="bg-[#212121] border border-[#3a3a3a] rounded p-3 space-y-2.5 text-xs">
        <div className="text-xs font-semibold text-white border-b border-[#333] pb-1.5">
          Коррекция выбросов температуры (MAD 3.0 + полином)
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <div>
            <label className="block text-[#9e9e9e] mb-1">Резонатор</label>
            <select
              value={selId ?? ''}
              onChange={(e) => setSelId(Number(e.target.value) || null)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1.5"
            >
              {resonators.slice(0, 60).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.nRaw} ({r.msk})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[#9e9e9e] mb-1">Параметр</label>
            <select
              value={param}
              onChange={(e) => setParam(e.target.value)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1.5"
            >
              <option value="fPpm">F, ppm</option>
              <option value="rOhm">R, Ом</option>
              <option value="flPpm">FL, ppm</option>
              <option value="qK">Q</option>
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={runCorrection}
              disabled={busy || selId === null}
              className="w-full py-2 rounded border text-xs font-medium flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60 bg-[#f0c05a]/20 border-[#f0c05a]/50 text-[#ffe2ae] hover:bg-[#f0c05a]/30"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>{busy ? 'Расчёт…' : 'Проверить выбросы'}</span>
            </button>
          </div>
        </div>

        {correction && (
          <div className="space-y-2">
            <div className="font-mono-tech text-[11px] text-[#ccc] bg-[#121212] p-2 rounded border border-[#2a2a2a] flex flex-wrap gap-x-4">
              <span>медиана: {correction.median.toFixed(3)}</span>
              <span>σ (1.4826·MAD): {correction.sigma.toFixed(4)}</span>
              <span>порог: {correction.threshold ? correction.threshold.toFixed(3) : '—'}</span>
              <span className={correction.outliers.length > 0 ? 'text-[#f0c05a]' : 'text-[#38bd71]'}>
                выбросов: {correction.outliers.length}
              </span>
              <span>степень полинома: {correction.degree}</span>
            </div>
            <ChartSvg
              title={`Кривая ${correction.param} резонатора ${correction.n}: до и после коррекции`}
              xLabel="T, °C"
              yLabel={param === 'rOhm' ? 'R, Ом' : 'ppm'}
              series={corrSeries}
              height={280}
            />
          </div>
        )}
      </section>
    </div>
  );
};

// ===========================================================================
// Вкладка электроизмерений — сессии замеров (KH7700 / TCH2200 / Saunders)
// ===========================================================================

const MeasureElecTab: React.FC<{ onLog: MeasurementsViewProps['onLog'] }> = ({ onLog }) => {
  const [sessions, setSessions] = useState<ElecSession[] | null>(null);

  useEffect(() => {
    measureApi
      .elecSessions()
      .then((data) => setSessions(data.sessions))
      .catch((e) => onLog('MeasureElec', (e as Error).message, 'error'));
  }, [onLog]);

  return (
    <div className="p-2.5 space-y-2.5">
      <section className="bg-[#212121] border border-[#3a3a3a] rounded p-3">
        <div className="flex items-center justify-between border-b border-[#333] pb-2 mb-2">
          <span className="text-xs font-semibold text-white">
            Измерения электрических параметров (KH7700 / TCH2200 / Saunders)
          </span>
          <span className="text-[11px] text-[#9e9e9e]">
            Загруженные сессии замеров ({sessions?.length ?? 0})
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
            {(sessions ?? []).map((m) => (
              <tr key={m.measureId} className="hover:bg-[#222]">
                <td className="px-2 py-1.5 text-[#87cefa]">{m.measureId}</td>
                <td className="px-2 py-1.5 font-sans">{m.machine}</td>
                <td className="px-2 py-1.5 font-sans">{m.spc}</td>
                <td className="px-2 py-1.5">{m.msk}</td>
                <td className="px-2 py-1.5 font-sans">{m.slotName}</td>
                <td className="px-2 py-1.5 text-[#999]">{m.date}</td>
                <td className="px-2 py-1.5 text-right text-[#38bd71]">
                  {m.pass} / {m.total}
                </td>
              </tr>
            ))}
            {sessions === null && (
              <tr>
                <td colSpan={7} className="px-2 py-3 text-center text-[#888]">
                  Загрузка сессий с сервера…
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
};

// ===========================================================================

export const MeasurementsView: React.FC<MeasurementsViewProps> = ({ mode, specs, onLog }) => {
  const body = useMemo(() => {
    switch (mode) {
      case 'freq_measure':
        return <FreqMeasureTab onLog={onLog} />;
      case 'rt_stand':
        return <RtStandTab specs={specs} onLog={onLog} />;
      case 'virtual_measure':
        return <VirtualMeasureTab specs={specs} onLog={onLog} />;
      case 'temp_profiles':
        return <TempProfilesTab onLog={onLog} />;
      default:
        return <MeasureElecTab onLog={onLog} />;
    }
  }, [mode, specs, onLog]);

  return <div className="h-full overflow-auto">{body}</div>;
};
