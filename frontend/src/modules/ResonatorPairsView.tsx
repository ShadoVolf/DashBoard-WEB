import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { GitMerge, Play, Download, RotateCcw, Plus, X } from 'lucide-react';
import { Specification } from '../types/morion';
import {
  MatchedPairApi,
  PairMatchStatsApi,
  PairPoolItemApi,
  pairsApi,
} from '../api/pairs';

interface ResonatorPairsViewProps {
  specs: Specification[];
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

const fmt = (v: number | null | undefined, digits = 3): string => {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return '—';
  return Number(v).toFixed(digits);
};

export const ResonatorPairsView: React.FC<ResonatorPairsViewProps> = ({ specs, onLog }) => {
  const specNames = useMemo(
    () => specs.filter((s) => !s.deleted).map((s) => s.name),
    [specs]
  );

  const [spec1, setSpec1] = useState<string>(specNames[0] ?? '');
  const [spec2, setSpec2] = useState<string>(specNames[1] ?? '');
  const [useF, setUseF] = useState<boolean>(true);
  const [useR, setUseR] = useState<boolean>(true);
  const [targetDeltaF, setTargetDeltaF] = useState<number>(0.0);
  const [maxPpm, setMaxPpm] = useState<number>(3.0);
  const [maxOhm, setMaxOhm] = useState<number>(8.0);
  const [maxPairs, setMaxPairs] = useState<number>(50);
  const [algorithm, setAlgorithm] = useState<'min_diff' | 'max_count'>('min_diff');

  const [pool, setPool] = useState<PairPoolItemApi[]>([]);
  const [measureIdInput, setMeasureIdInput] = useState<string>('');
  const [poolMskInput, setPoolMskInput] = useState<string>('');
  const [showPool, setShowPool] = useState<boolean>(false);

  const [lastPairs, setLastPairs] = useState<MatchedPairApi[]>([]);
  const [lastStats, setLastStats] = useState<PairMatchStatsApi | null>(null);
  const [busy, setBusy] = useState<boolean>(false);

  const reloadPool = useCallback(async () => {
    try {
      const result = await pairsApi.pool(false);
      setPool(result.pool);
      return result.pool;
    } catch (e) {
      onLog('Resonator_Pairs', `Пул: ${(e as Error).message}`, 'error');
      return [];
    }
  }, [onLog]);

  useEffect(() => {
    void reloadPool();
  }, [reloadPool]);

  useEffect(() => {
    if (!spec1 && specNames.length > 0) setSpec1(specNames[0]);
    if (!spec2 && specNames.length > 1) setSpec2(specNames[1]);
  }, [specNames, spec1, spec2]);

  const freeCount1 = pool.filter((p) => p.status === 'free' && p.spc === spec1).length;
  const freeCount2 = pool.filter((p) => p.status === 'free' && p.spc === spec2).length;

  const addToPoolByMeasure = async () => {
    const mid = Number(measureIdInput.trim());
    if (!Number.isFinite(mid) || mid <= 0) {
      onLog('Resonator_Pairs', 'Укажите числовой ID замера (measure_id)', 'warn');
      return;
    }
    try {
      const result = await pairsApi.poolAdd({ measureId: mid });
      onLog('Resonator_Pairs', `В пул добавлено резонаторов: ${result.added} (замер ${mid})`, 'success');
      setMeasureIdInput('');
      await reloadPool();
    } catch (e) {
      onLog('Resonator_Pairs', (e as Error).message, 'error');
    }
  };

  const addToPoolByMsk = async () => {
    const msk = poolMskInput.trim();
    if (!msk) {
      onLog('Resonator_Pairs', 'Укажите МСК партии', 'warn');
      return;
    }
    try {
      const result = await pairsApi.poolAdd({ msk });
      onLog(
        'Resonator_Pairs',
        `В пул добавлено резонаторов: ${result.added} (замеров ${result.measures}, МСК ${msk})`,
        'success'
      );
      setPoolMskInput('');
      await reloadPool();
    } catch (e) {
      onLog('Resonator_Pairs', (e as Error).message, 'error');
    }
  };

  const removeFromPool = async (id: number) => {
    try {
      await pairsApi.poolRemove([id]);
      await reloadPool();
    } catch (e) {
      onLog('Resonator_Pairs', (e as Error).message, 'error');
    }
  };

  const resetPool = async () => {
    try {
      await pairsApi.poolResetUsed();
      const cleared = await pairsApi.poolClear();
      setLastPairs([]);
      setLastStats(null);
      onLog(
        'Resonator_Pairs',
        `Пул резонаторов сброшен (все свободны; очищено записей: ${cleared.deleted})`,
        'info'
      );
      await reloadPool();
    } catch (e) {
      onLog('Resonator_Pairs', (e as Error).message, 'error');
    }
  };

  const runMatch = async () => {
    setBusy(true);
    try {
      const res = await pairsApi.form({
        spec1,
        spec2,
        useF,
        useR,
        maxPpm,
        maxOhm,
        maxPairs,
        targetDeltaF,
        algorithm,
      });
      setLastPairs(res.pairs);
      setLastStats(res.stats);
      if (res.stats.error) {
        onLog('Resonator_Pairs', res.stats.error, 'warn');
      } else {
        onLog(
          'Resonator_Pairs',
          `Подобрано пар: ${res.pairs.length} из ${res.stats.candidates} кандидатов (${spec1} ↔ ${spec2})`,
          'success'
        );
      }
    } catch (e) {
      onLog('Resonator_Pairs', (e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const commitPairs = async () => {
    if (lastPairs.length === 0) return;
    try {
      const result = await pairsApi.save(lastPairs);
      const usedIds = new Set<number>();
      for (const p of lastPairs) {
        usedIds.add(p.poolId1);
        usedIds.add(p.poolId2);
      }
      onLog(
        'Resonator_Pairs',
        `Зафиксировано пар: ${result.saved} (${usedIds.size} резонаторов помечены как used)`,
        'success'
      );
      setLastPairs([]);
      await reloadPool();
    } catch (e) {
      onLog('Resonator_Pairs', (e as Error).message, 'error');
    }
  };

  const exportCsv = () => {
    if (lastPairs.length === 0) return;
    const headers = [
      '№',
      'Номер_1',
      'Спец_1',
      'F1_ppm',
      'R1_Ом',
      'Номер_2',
      'Спец_2',
      'F2_ppm',
      'R2_Ом',
      'F1-F2_ppm',
      'Откл_от_цели',
      'dR_Ом',
    ];
    const lines = [
      headers.join(';'),
      ...lastPairs.map((p, idx) =>
        [
          idx + 1,
          p.n1,
          p.spc1,
          fmt(p.f1, 3),
          fmt(p.r1, 3),
          p.n2,
          p.spc2,
          fmt(p.f2, 3),
          fmt(p.r2, 3),
          fmt(p.signedDeltaF, 3),
          fmt(p.devFromTarget, 3),
          fmt(p.deltaR, 3),
        ].join(';')
      ),
    ];
    const blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Resonator_Pairs_${spec1}_${spec2}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    onLog('Resonator_Pairs', `Экспорт пар (${lastPairs.length}) в CSV`, 'success');
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      {/* Left Settings */}
      <aside className="lg:col-span-4 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 space-y-3 overflow-auto">
        <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
          <span className="text-xs font-semibold text-[#e2e2e2] flex items-center gap-1.5">
            <GitMerge className="w-4 h-4 text-[#cc99ff]" /> Формирование пар резонаторов
          </span>
          <button
            type="button"
            onClick={resetPool}
            className="text-[11px] px-2 py-0.5 bg-[#2e2e2e] hover:bg-[#3a3a3a] border border-[#444] rounded flex items-center gap-1 cursor-pointer"
          >
            <RotateCcw className="w-3 h-3" /> Сброс пула
          </button>
        </div>

        <div className="bg-[#181818] border border-[#333] rounded p-2.5 space-y-2 text-xs">
          <div className="flex items-center justify-between text-[11px] font-mono-tech text-[#9e9e9e]">
            <span>
              Пул: <strong className="text-[#c8c8c8]">{pool.length}</strong> · свободно{' '}
              <strong className="text-[#38bd71]">{pool.filter((p) => p.status === 'free').length}</strong> ·
              used <strong className="text-[#f0c05a]">{pool.filter((p) => p.status === 'used').length}</strong>
            </span>
            <button
              type="button"
              onClick={() => setShowPool((v) => !v)}
              className="text-[#87cefa] cursor-pointer font-sans"
            >
              {showPool ? 'скрыть' : 'показать'}
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">ID замера</label>
              <div className="flex gap-1">
                <input
                  type="text"
                  value={measureIdInput}
                  onChange={(e) => setMeasureIdInput(e.target.value)}
                  placeholder="272999"
                  className="w-full bg-[#252525] border border-[#444] rounded px-2 py-1 font-mono-tech"
                />
                <button
                  type="button"
                  onClick={addToPoolByMeasure}
                  title="Добавить замер в пул"
                  className="px-2 bg-[#2a2a2a] border border-[#444] rounded hover:bg-[#333] cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">МСК партии</label>
              <div className="flex gap-1">
                <input
                  type="text"
                  value={poolMskInput}
                  onChange={(e) => setPoolMskInput(e.target.value)}
                  placeholder="26-6130*"
                  className="w-full bg-[#252525] border border-[#444] rounded px-2 py-1 font-mono-tech"
                />
                <button
                  type="button"
                  onClick={addToPoolByMsk}
                  title="Добавить все замеры партии в пул"
                  className="px-2 bg-[#2a2a2a] border border-[#444] rounded hover:bg-[#333] cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>

        {showPool && (
          <div className="border border-[#333] rounded overflow-auto max-h-[220px]">
            <table className="w-full text-[11px] font-mono-tech border-collapse">
              <thead className="bg-[#2a2a2a] text-[#ccc] sticky top-0">
                <tr>
                  <th className="px-1.5 py-1 text-left">Спец</th>
                  <th className="px-1.5 py-1 text-left">МСК</th>
                  <th className="px-1.5 py-1 text-left">Номер</th>
                  <th className="px-1.5 py-1 text-right">F, ppm</th>
                  <th className="px-1.5 py-1 text-right">R, Ом</th>
                  <th className="px-1.5 py-1 text-center">Статус</th>
                  <th className="px-1.5 py-1" />
                </tr>
              </thead>
              <tbody className="divide-y divide-[#282828] bg-[#181818]">
                {pool.map((p) => (
                  <tr key={p.id} className="hover:bg-[#222]">
                    <td className="px-1.5 py-0.5">{p.spc}</td>
                    <td className="px-1.5 py-0.5 text-[#9e9e9e]">{p.msk}</td>
                    <td className="px-1.5 py-0.5 text-white">{p.nNormalized}</td>
                    <td className="px-1.5 py-0.5 text-right">{fmt(p.fValue, 3)}</td>
                    <td className="px-1.5 py-0.5 text-right">{fmt(p.rValue, 2)}</td>
                    <td
                      className={`px-1.5 py-0.5 text-center ${
                        p.status === 'free' ? 'text-[#38bd71]' : 'text-[#f0c05a]'
                      }`}
                    >
                      {p.status}
                    </td>
                    <td className="px-1.5 py-0.5 text-center">
                      <button
                        type="button"
                        onClick={() => removeFromPool(p.id)}
                        className="text-[#ff8f8f] hover:text-white cursor-pointer"
                        title="Убрать из пула"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </td>
                  </tr>
                ))}
                {pool.length === 0 && (
                  <tr>
                    <td colSpan={7} className="p-3 text-center font-sans text-[#777]">
                      Пул пуст — добавьте замеры по ID или МСК
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        <div className="grid grid-cols-2 gap-2 text-xs">
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
              Спецификация 1 <span className="text-[#87cefa]">({freeCount1} своб.)</span>
            </label>
            <select
              value={spec1}
              onChange={(e) => setSpec1(e.target.value)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1"
            >
              {specNames.map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
              Спецификация 2 <span className="text-[#87cefa]">({freeCount2} своб.)</span>
            </label>
            <select
              value={spec2}
              onChange={(e) => setSpec2(e.target.value)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1"
            >
              {specNames.map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="bg-[#181818] border border-[#333] rounded p-2.5 space-y-2 text-xs">
          <label className="flex items-center gap-2 cursor-pointer font-medium">
            <input
              type="checkbox"
              checked={useF}
              onChange={(e) => setUseF(e.target.checked)}
            />
            <span>Учитывать частоту (F1 − F2)</span>
          </label>
          <div className="grid grid-cols-2 gap-2 pl-5">
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
                Целевая ΔF (ppm)
              </label>
              <input
                type="number"
                step="0.1"
                value={targetDeltaF}
                onChange={(e) => setTargetDeltaF(Number(e.target.value))}
                className="w-full bg-[#252525] border border-[#444] rounded px-2 py-1 font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
                Допуск ±dFmax (ppm)
              </label>
              <input
                type="number"
                step="0.1"
                value={maxPpm}
                onChange={(e) => setMaxPpm(Number(e.target.value))}
                className="w-full bg-[#252525] border border-[#444] rounded px-2 py-1 font-mono-tech"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 cursor-pointer font-medium pt-1">
            <input
              type="checkbox"
              checked={useR}
              onChange={(e) => setUseR(e.target.checked)}
            />
            <span>Учитывать сопротивление |R1 − R2|</span>
          </label>
          <div className="grid grid-cols-2 gap-2 pl-5">
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
                Макс. dRmax (Ом)
              </label>
              <input
                type="number"
                step="0.5"
                value={maxOhm}
                onChange={(e) => setMaxOhm(Number(e.target.value))}
                className="w-full bg-[#252525] border border-[#444] rounded px-2 py-1 font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
                Макс. кол-во пар
              </label>
              <input
                type="number"
                min={1}
                max={10000}
                value={maxPairs}
                onChange={(e) => setMaxPairs(Number(e.target.value) || 1)}
                className="w-full bg-[#252525] border border-[#444] rounded px-2 py-1 font-mono-tech"
              />
            </div>
          </div>
        </div>

        <div className="text-xs">
          <label className="block text-[11px] text-[#9e9e9e] mb-1">Алгоритм отбора</label>
          <div className="flex gap-3">
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="radio"
                checked={algorithm === 'min_diff'}
                onChange={() => setAlgorithm('min_diff')}
              />
              <span>min_diff (миним. разброс)</span>
            </label>
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="radio"
                checked={algorithm === 'max_count'}
                onChange={() => setAlgorithm('max_count')}
              />
              <span>max_count</span>
            </label>
          </div>
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={runMatch}
            className="flex-1 py-1.5 bg-[#cc99ff]/25 hover:bg-[#cc99ff]/35 disabled:opacity-50 border border-[#cc99ff]/50 text-[#eedbff] text-xs font-medium rounded flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" /> {busy ? 'Подбор…' : 'Подобрать пары'}
          </button>
          {lastPairs.length > 0 && (
            <button
              type="button"
              onClick={commitPairs}
              className="px-3 py-1.5 bg-[#38bd71]/25 hover:bg-[#38bd71]/35 border border-[#38bd71]/50 text-[#a5f3c5] text-xs rounded cursor-pointer"
            >
              Зафиксировать
            </button>
          )}
        </div>

        {lastStats && (
          <div className="bg-[#181818] border border-[#333] rounded p-2 text-[11px] font-mono-tech space-y-1">
            <div>Свободно в пуле: {lastStats.poolFree} / {lastStats.poolTotal}</div>
            <div>Кандидатов (матрица {lastStats.spec1Count}×{lastStats.spec2Count}): {lastStats.candidates}</div>
            <div>Отсеяно по F: {lastStats.rejectedFPpm} · по R: {lastStats.rejectedROhm}</div>
            <div className="text-[#38bd71]">Отобрано пар: {lastStats.selected}</div>
            {lastStats.error && <div className="text-[#ff8585] font-sans">{lastStats.error}</div>}
          </div>
        )}
      </aside>

      {/* Right Table */}
      <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col min-h-0">
        <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#333]">
          <span className="text-xs font-semibold text-[#e2e2e2]">
            Сформированные пары ({lastPairs.length})
          </span>
          <button
            type="button"
            disabled={lastPairs.length === 0}
            onClick={exportCsv}
            className="flex items-center gap-1.5 px-2.5 py-1 bg-[#38bd71]/20 hover:bg-[#38bd71]/30 disabled:opacity-40 border border-[#38bd71]/40 text-[#9cf2be] text-xs rounded cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> Экспорт CSV
          </button>
        </div>

        <div className="flex-1 overflow-auto border border-[#333] rounded">
          <table className="w-full text-xs font-mono-tech border-collapse">
            <thead className="bg-[#2a2a2a] text-[#ccc] sticky top-0">
              <tr>
                <th className="px-2 py-1.5 text-left">#</th>
                <th className="px-2 py-1.5 text-left">Номер 1</th>
                <th className="px-2 py-1.5 text-right">F1, ppm</th>
                <th className="px-2 py-1.5 text-right">R1, Ом</th>
                <th className="px-2 py-1.5 text-left">Номер 2</th>
                <th className="px-2 py-1.5 text-right">F2, ppm</th>
                <th className="px-2 py-1.5 text-right">R2, Ом</th>
                <th className="px-2 py-1.5 text-right">F1−F2, ppm</th>
                <th className="px-2 py-1.5 text-right">Откл. от цели</th>
                <th className="px-2 py-1.5 text-right">|R1−R2|, Ом</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#282828] bg-[#181818]">
              {lastPairs.length === 0 ? (
                <tr>
                  <td colSpan={10} className="p-6 text-center font-sans text-[#777]">
                    Добавьте замеры в пул и нажмите «Подобрать пары» — матричный алгоритм
                    выполняется на сервере (сверен с mathEngine.ts)
                  </td>
                </tr>
              ) : (
                lastPairs.map((p, idx) => (
                  <tr key={`${p.poolId1}-${p.poolId2}`} className="hover:bg-[#222]">
                    <td className="px-2 py-1 text-[#888]">{idx + 1}</td>
                    <td className="px-2 py-1 text-white">{p.n1}</td>
                    <td className="px-2 py-1 text-right">{fmt(p.f1)}</td>
                    <td className="px-2 py-1 text-right">{fmt(p.r1, 2)}</td>
                    <td className="px-2 py-1 text-white">{p.n2}</td>
                    <td className="px-2 py-1 text-right">{fmt(p.f2)}</td>
                    <td className="px-2 py-1 text-right">{fmt(p.r2, 2)}</td>
                    <td className="px-2 py-1 text-right text-[#87cefa]">
                      {fmt(p.signedDeltaF)}
                    </td>
                    <td className="px-2 py-1 text-right text-[#38bd71]">
                      {fmt(p.devFromTarget)}
                    </td>
                    <td className="px-2 py-1 text-right text-[#f0c05a]">
                      {fmt(p.deltaR, 2)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
