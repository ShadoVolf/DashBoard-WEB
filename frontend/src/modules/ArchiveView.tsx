import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Archive, Download, Search, Trash2, Eye, RotateCcw } from 'lucide-react';
import { Specification } from '../types/morion';
import {
  ArchiveFilters,
  ArchiveRecord,
  ArchiveSearchResult,
  CascadeOptions,
  TempTableRecord,
  archiveApi,
} from '../api/archive';

interface ArchiveViewProps {
  specs: Specification[];
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

const SENTINELS = {
  all: 'Все',
  allMsk: 'Все МСК',
  allDates: 'Все даты',
  allFiles: 'Все файлы',
};

const PAGE_SIZE = 50;

const defaultFilters: ArchiveFilters = {
  source: 'Основная',
  rtype: SENTINELS.all,
  spc: SENTINELS.all,
  msk: SENTINELS.allMsk,
  date: SENTINELS.allDates,
  file: SENTINELS.allFiles,
  status: SENTINELS.all,
};

export const ArchiveView: React.FC<ArchiveViewProps> = ({ specs, onLog }) => {
  const [filters, setFilters] = useState<ArchiveFilters>(defaultFilters);
  const [numberQuery, setNumberQuery] = useState<string>('');
  const [numbersInput, setNumbersInput] = useState<string>('');
  const [options, setOptions] = useState<CascadeOptions | null>(null);
  const [data, setData] = useState<ArchiveSearchResult | null>(null);
  const [page, setPage] = useState<number>(1);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [inspectRow, setInspectRow] = useState<TempTableRecord | null>(null);
  const [loading, setLoading] = useState<boolean>(false);

  /** Дебаунс ввода номеров — чтобы не дёргать сервер на каждый символ. */
  useEffect(() => {
    const t = setTimeout(() => {
      setNumbersInput(numberQuery.trim());
      setPage(1);
    }, 400);
    return () => clearTimeout(t);
  }, [numberQuery]);

  /** Каскадные опции перезагружаются при смене любого уровня фильтра (ленивая загрузка). */
  const reloadCascade = useCallback(async () => {
    try {
      const opts = await archiveApi.cascade(filters);
      setOptions(opts);
    } catch (e) {
      onLog('Archive_View', `Каскад фильтров: ${(e as Error).message}`, 'error');
    }
  }, [filters, onLog]);

  const reloadSearch = useCallback(
    async (targetPage: number) => {
      setLoading(true);
      try {
        const result = await archiveApi.search(
          filters,
          numbersInput,
          targetPage,
          PAGE_SIZE
        );
        setData(result);
      } catch (e) {
        onLog('Archive_View', `Поиск: ${(e as Error).message}`, 'error');
      } finally {
        setLoading(false);
      }
    },
    [filters, numbersInput, onLog]
  );

  useEffect(() => {
    void reloadCascade();
  }, [reloadCascade]);

  useEffect(() => {
    void reloadSearch(page);
  }, [reloadSearch, page]);

  const setFilter = (patch: Partial<ArchiveFilters>) => {
    setFilters((prev) => ({ ...prev, ...patch }));
    setPage(1);
    setSelectedIds([]);
  };

  const activeSpecObj = useMemo(() => {
    const targetSpc = filters.spc !== SENTINELS.all ? filters.spc : data?.rows[0]?.spc;
    return specs.find((s) => s.name === targetSpc);
  }, [specs, filters.spc, data]);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleDeleteSelected = async () => {
    if (selectedIds.length === 0) return;
    try {
      const result = await archiveApi.delete(selectedIds);
      onLog('Archive_View', `Удалено записей из архива: ${result.deleted}`, 'warn');
      setSelectedIds([]);
      await reloadSearch(page);
    } catch (e) {
      onLog('Archive_View', `Удаление: ${(e as Error).message}`, 'error');
    }
  };

  const handleRestoreLast = async () => {
    try {
      const log = await archiveApi.deletedLog(true);
      if (log.entries.length === 0) {
        onLog('Archive_View', 'Восстанавливать нечего — журнал удалений пуст', 'info');
        return;
      }
      const target = log.entries[0];
      await archiveApi.restore(target.id);
      onLog('Archive_View', `Восстановлена запись ${target.n}`, 'success');
      await reloadSearch(page);
    } catch (e) {
      onLog('Archive_View', `Восстановление: ${(e as Error).message}`, 'error');
    }
  };

  const openTempTable = async (row: ArchiveRecord) => {
    try {
      const record = await archiveApi.tempTable(row.id);
      setInspectRow(record);
    } catch (e) {
      onLog('Archive_View', `ТЧХ: ${(e as Error).message}`, 'error');
    }
  };

  const exportCsv = () => {
    const url = archiveApi.exportUrl(filters, numbersInput);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Archive_Export_${filters.spc === SENTINELS.all ? 'All' : filters.spc}.csv`;
    a.click();
    onLog(
      'Archive_View',
      `Экспорт архива (${data?.total ?? 0} строк) — ${filters.spc === SENTINELS.all ? 'All' : filters.spc}`,
      'success'
    );
  };

  return (
    <div className="flex flex-col gap-2.5 h-full p-2.5">
      {/* Cascade Filter Bar */}
      <section className="bg-[#212121] border border-[#3a3a3a] rounded p-2.5 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#333] pb-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#e2e2e2]">
            <Archive className="w-4 h-4 text-[#87cefa]" />
            <span>Архив БД — Каскадный поиск</span>
            <span className="text-[11px] font-mono-tech text-[#9e9e9e]">
              (найдено: {data?.total ?? 0}{loading ? ' …' : ''})
            </span>
          </div>

          <div className="flex items-center gap-2">
            {selectedIds.length > 0 && (
              <button
                type="button"
                onClick={handleDeleteSelected}
                className="flex items-center gap-1 px-2.5 py-1 text-xs rounded bg-[#ff0000]/25 hover:bg-[#ff0000]/35 border border-[#ff0000]/50 text-[#ffbbbb] cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Удалить ({selectedIds.length})</span>
              </button>
            )}
            <button
              type="button"
              onClick={handleRestoreLast}
              title="Восстановить последнюю удалённую запись (журнал удалений)"
              className="flex items-center gap-1 px-2.5 py-1 text-xs rounded bg-[#2e2e2e] hover:bg-[#3a3a3a] border border-[#444] text-[#c8c8c8] cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Восстановить</span>
            </button>
            <button
              type="button"
              onClick={exportCsv}
              className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded bg-[#38bd71]/20 hover:bg-[#38bd71]/30 border border-[#38bd71]/40 text-[#9cf2be] cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Экспорт CSV</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-7 gap-2">
          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Таблица-источник</label>
            <select
              value={filters.source}
              onChange={(e) => setFilter({ source: e.target.value })}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {(options?.sources ?? ['Основная', 'Временная', 'Архивная', 'Все']).map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Тип резонатора</label>
            <select
              value={filters.rtype}
              onChange={(e) =>
                setFilter({ rtype: e.target.value, spc: SENTINELS.all, msk: SENTINELS.allMsk, date: SENTINELS.allDates })
              }
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {[SENTINELS.all, ...(options?.types ?? [])].map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Спецификация</label>
            <select
              value={filters.spc}
              onChange={(e) =>
                setFilter({ spc: e.target.value, msk: SENTINELS.allMsk, date: SENTINELS.allDates })
              }
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {[SENTINELS.all, ...(options?.specs ?? [])].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">МСК</label>
            <select
              value={filters.msk}
              onChange={(e) => setFilter({ msk: e.target.value, date: SENTINELS.allDates })}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs font-mono-tech"
            >
              {[SENTINELS.allMsk, ...(options?.msks ?? [])].map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Дата</label>
            <select
              value={filters.date}
              onChange={(e) => setFilter({ date: e.target.value })}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {[SENTINELS.allDates, ...(options?.dates ?? [])].map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Статус</label>
            <select
              value={filters.status}
              onChange={(e) => setFilter({ status: e.target.value })}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              <option value={SENTINELS.all}>Все</option>
              <option value="Годен">Годен</option>
              <option value="Брак">Брак</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Поиск по номерам</label>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#777] absolute left-2 top-1.5" />
              <input
                type="text"
                value={numberQuery}
                onChange={(e) => setNumberQuery(e.target.value)}
                placeholder="826-88-001, JN4450-JN4460"
                className="w-full bg-[#1a1a1a] border border-[#444] rounded pl-7 pr-2 py-1 text-xs font-mono-tech"
              />
            </div>
          </div>
        </div>

        {/* Active Spec Norms Strip */}
        {activeSpecObj && (
          <div className="bg-[#191919] border border-[#323232] rounded px-2.5 py-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] font-mono-tech">
            <span className="font-sans font-semibold text-[#87cefa]">
              Нормы ({activeSpecObj.name}):
            </span>
            {Object.entries(activeSpecObj.norms)
              .filter(([, n]) => n.use)
              .map(([k, n]) => (
                <span key={k} className="text-[#c0c0c0]">
                  {k}: [{n.min ?? '−∞'}..{n.max ?? '+∞'}]
                </span>
              ))}
          </div>
        )}
      </section>

      {/* Main Archive Data Table */}
      <section className="bg-[#212121] border border-[#3a3a3a] rounded flex-1 overflow-auto min-h-[280px]">
        <table className="w-full text-xs font-mono-tech border-collapse">
          <thead className="bg-[#2a2a2a] text-[#c8c8c8] sticky top-0 z-10">
            <tr>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-center">
                <input
                  type="checkbox"
                  checked={(data?.rows.length ?? 0) > 0 && selectedIds.length === data?.rows.length}
                  onChange={(e) =>
                    setSelectedIds(e.target.checked ? (data?.rows ?? []).map((r) => r.id) : [])
                  }
                />
              </th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-left">Номер</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-left">Спецификация</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-left">МСК</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-left">Слот</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-left">Дата</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">Fr, ppm</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">R, Ом</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">C0, пФ</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">C1, фФ</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">Q, k</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">Fptp</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-right">Mono</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-center">Статус</th>
              <th className="px-2 py-1.5 border-b border-[#3a3a3a] text-center">ТЧХ</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#282828] bg-[#181818]">
            {(data?.rows ?? []).map((r) => (
              <tr key={r.id} className="hover:bg-[#222222]">
                <td className="px-2 py-1 text-center">
                  <input
                    type="checkbox"
                    checked={selectedIds.includes(r.id)}
                    onChange={() => toggleSelect(r.id)}
                  />
                </td>
                <td className="px-2 py-1 text-white font-medium">{r.nRaw}</td>
                <td className="px-2 py-1 font-sans">{r.spc}</td>
                <td className="px-2 py-1 text-[#9e9e9e]">{r.msk}</td>
                <td className="px-2 py-1 font-sans text-[#b5b5b5]">{r.slotName}</td>
                <td className="px-2 py-1 text-[#9e9e9e]">{r.date}</td>
                <td className="px-2 py-1 text-right">{r.Fr.toFixed(2)}</td>
                <td className="px-2 py-1 text-right">{r.R.toFixed(2)}</td>
                <td className="px-2 py-1 text-right">{r.C0.toFixed(2)}</td>
                <td className="px-2 py-1 text-right">{r.C1.toFixed(2)}</td>
                <td className="px-2 py-1 text-right">{r.Q.toFixed(1)}</td>
                <td className="px-2 py-1 text-right">{r.Fptp.toFixed(2)}</td>
                <td className="px-2 py-1 text-right">{r.Mono.toFixed(2)}</td>
                <td className="px-2 py-1 text-center font-sans">
                  <span
                    className={`px-1.5 py-0.5 rounded-xs text-[11px] ${
                      r.status === 'Годен'
                        ? 'bg-[#38bd71]/20 text-[#6ce69f]'
                        : 'bg-[#ff4d4d]/20 text-[#ff8f8f]'
                    }`}
                  >
                    {r.status}
                    {r.defectCode ? ` (${r.defectCode})` : ''}
                  </span>
                </td>
                <td className="px-2 py-1 text-center">
                  <button
                    type="button"
                    onClick={() => void openTempTable(r)}
                    className="p-0.5 text-[#87cefa] hover:text-white cursor-pointer"
                    title="Просмотр точек ТЧХ"
                  >
                    <Eye className="w-3.5 h-3.5 inline" />
                  </button>
                </td>
              </tr>
            ))}
            {(data?.rows.length ?? 0) === 0 && (
              <tr>
                <td colSpan={15} className="p-6 text-center font-sans text-[#777]">
                  Нет записей по выбранным фильтрам
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      {/* Pagination Bar */}
      <div className="flex items-center justify-between bg-[#212121] border border-[#3a3a3a] rounded px-2.5 py-1.5 text-xs">
        <span className="font-mono-tech text-[#9e9e9e]">
          Всего {data?.total ?? 0} · страница {data?.page ?? 1} из {data?.pages ?? 1}
        </span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={(data?.page ?? 1) <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="px-2 py-0.5 bg-[#2a2a2a] border border-[#444] rounded disabled:opacity-40 cursor-pointer disabled:cursor-default"
          >
            ← Назад
          </button>
          <button
            type="button"
            disabled={(data?.page ?? 1) >= (data?.pages ?? 1)}
            onClick={() => setPage((p) => p + 1)}
            className="px-2 py-0.5 bg-[#2a2a2a] border border-[#444] rounded disabled:opacity-40 cursor-pointer disabled:cursor-default"
          >
            Вперёд →
          </button>
        </div>
      </div>

      {/* Temperature Points Quick Modal */}
      {inspectRow && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <div className="bg-[#212121] border border-[#4a4a4a] rounded max-w-2xl w-full max-h-[80vh] flex flex-col">
            <div className="bg-[#2c445c] px-3 py-2 flex items-center justify-between text-xs font-semibold text-white">
              <span>
                Температурная таблица — {inspectRow.nRaw} ({inspectRow.spc} / {inspectRow.msk})
              </span>
              <button
                type="button"
                onClick={() => setInspectRow(null)}
                className="px-2 py-0.5 bg-[#1b2b3a] rounded cursor-pointer"
              >
                Закрыть
              </button>
            </div>
            <div className="p-3 overflow-auto">
              <table className="w-full text-xs font-mono-tech border-collapse">
                <thead className="bg-[#292929] text-[#c8c8c8]">
                  <tr>
                    <th className="px-2 py-1 text-right">T, °C</th>
                    <th className="px-2 py-1 text-right">F, ppm</th>
                    <th className="px-2 py-1 text-right">FL, ppm</th>
                    <th className="px-2 py-1 text-right">R, Ом</th>
                    <th className="px-2 py-1 text-right">Q, ×1000</th>
                    <th className="px-2 py-1 text-right">C0, пФ</th>
                    <th className="px-2 py-1 text-right">Rb, Ом</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#2b2b2b] bg-[#181818]">
                  {inspectRow.points.map((pt) => (
                    <tr key={pt.temp}>
                      <td className="px-2 py-1 text-right text-[#87cefa]">{pt.temp}</td>
                      <td className="px-2 py-1 text-right">{pt.fPpm.toFixed(3)}</td>
                      <td className="px-2 py-1 text-right">{pt.flPpm.toFixed(3)}</td>
                      <td className="px-2 py-1 text-right">{pt.rOhm.toFixed(3)}</td>
                      <td className="px-2 py-1 text-right">{pt.qK.toFixed(1)}</td>
                      <td className="px-2 py-1 text-right">{pt.c0Pf.toFixed(3)}</td>
                      <td className="px-2 py-1 text-right">{pt.rbOhm.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
