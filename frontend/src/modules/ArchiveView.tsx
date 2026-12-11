import React, { useMemo, useState } from 'react';
import { Archive, Download, Search, Trash2, Eye } from 'lucide-react';
import { ResonatorRecord, Specification } from '../types/morion';

interface ArchiveViewProps {
  records: ResonatorRecord[];
  specs: Specification[];
  onDeleteRecords: (ids: number[]) => void;
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

export const ArchiveView: React.FC<ArchiveViewProps> = ({
  records,
  specs,
  onDeleteRecords,
  onLog,
}) => {
  const [source, setSource] = useState<'Все' | 'Основная' | 'Временная' | 'Архивная'>('Основная');
  const [rtype, setRtype] = useState<string>('Все');
  const [spc, setSpc] = useState<string>('Все');
  const [msk, setMsk] = useState<string>('Все МСК');
  const [dateFilter, setDateFilter] = useState<string>('Все даты');
  const [numberQuery, setNumberQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<'Все' | 'Годен' | 'Брак'>('Все');
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [inspectRow, setInspectRow] = useState<ResonatorRecord | null>(null);

  const sourceRows = useMemo(
    () => (source === 'Все' ? records : records.filter((r) => r.source === source)),
    [records, source]
  );

  const rtypes = useMemo(
    () => ['Все', ...Array.from(new Set(sourceRows.map((r) => r.resonatorType)))],
    [sourceRows]
  );

  const spcList = useMemo(() => {
    const base = rtype === 'Все' ? sourceRows : sourceRows.filter((r) => r.resonatorType === rtype);
    return ['Все', ...Array.from(new Set(base.map((r) => r.spc)))];
  }, [sourceRows, rtype]);

  const mskList = useMemo(() => {
    const base = sourceRows.filter(
      (r) => (rtype === 'Все' || r.resonatorType === rtype) && (spc === 'Все' || r.spc === spc)
    );
    return ['Все МСК', ...Array.from(new Set(base.map((r) => r.msk)))];
  }, [sourceRows, rtype, spc]);

  const dateList = useMemo(() => {
    const base = sourceRows.filter(
      (r) =>
        (rtype === 'Все' || r.resonatorType === rtype) &&
        (spc === 'Все' || r.spc === spc) &&
        (msk === 'Все МСК' || r.msk === msk)
    );
    return ['Все даты', ...Array.from(new Set(base.map((r) => r.date)))];
  }, [sourceRows, rtype, spc, msk]);

  const filtered = useMemo(() => {
    const tokens = numberQuery
      .split(/[\s,;]+/)
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean);

    return sourceRows.filter((r) => {
      if (rtype !== 'Все' && r.resonatorType !== rtype) return false;
      if (spc !== 'Все' && r.spc !== spc) return false;
      if (msk !== 'Все МСК' && r.msk !== msk) return false;
      if (dateFilter !== 'Все даты' && r.date !== dateFilter) return false;
      if (statusFilter !== 'Все' && r.status !== statusFilter) return false;
      if (tokens.length > 0) {
        const hay = `${r.nRaw} ${r.measureId}`.toLowerCase();
        if (!tokens.some((tok) => hay.includes(tok))) return false;
      }
      return true;
    });
  }, [sourceRows, rtype, spc, msk, dateFilter, statusFilter, numberQuery]);

  const activeSpecObj = useMemo(() => {
    const targetSpc = spc !== 'Все' ? spc : filtered[0]?.spc;
    return specs.find((s) => s.name === targetSpc);
  }, [specs, spc, filtered]);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleDeleteSelected = () => {
    if (selectedIds.length === 0) return;
    onDeleteRecords(selectedIds);
    onLog('Archive_View', `Удалено записей из архива: ${selectedIds.length}`, 'warn');
    setSelectedIds([]);
  };

  const exportCsv = () => {
    const headers = ['ID', 'Measure_ID', 'Источник', 'Спецификация', 'МСК', 'Дата', 'Слот', 'Номер', 'Fr', 'R', 'C0', 'C1', 'L1', 'Q', 'Fptp', 'Mono', 'Статус'];
    const lines = [
      headers.join(';'),
      ...filtered.map((r) =>
        [
          r.id,
          r.measureId,
          r.source,
          r.spc,
          r.msk,
          r.date,
          r.slotName,
          r.nRaw,
          r.Fr,
          r.R,
          r.C0,
          r.C1,
          r.L1,
          r.Q,
          r.Fptp,
          r.Mono,
          r.status,
        ].join(';')
      ),
    ];
    const blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Archive_Export_${spc === 'Все' ? 'All' : spc}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    onLog('Archive_View', `Экспорт архива (${filtered.length} строк)`, 'success');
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
              (найдено: {filtered.length})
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
              value={source}
              onChange={(e) => setSource(e.target.value as typeof source)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {['Основная', 'Временная', 'Архивная', 'Все'].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Тип резонатора</label>
            <select
              value={rtype}
              onChange={(e) => {
                setRtype(e.target.value);
                setSpc('Все');
                setMsk('Все МСК');
              }}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {rtypes.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Спецификация</label>
            <select
              value={spc}
              onChange={(e) => {
                setSpc(e.target.value);
                setMsk('Все МСК');
              }}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {spcList.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">МСК</label>
            <select
              value={msk}
              onChange={(e) => setMsk(e.target.value)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {mskList.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Дата</label>
            <select
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              {dateList.map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Статус</label>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as typeof statusFilter)}
              className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 text-xs"
            >
              <option value="Все">Все</option>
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
                placeholder="826-88-001..."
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
                  checked={filtered.length > 0 && selectedIds.length === filtered.length}
                  onChange={(e) =>
                    setSelectedIds(e.target.checked ? filtered.map((r) => r.id) : [])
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
            {filtered.map((r) => (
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
                    onClick={() => setInspectRow(r)}
                    className="p-0.5 text-[#87cefa] hover:text-white cursor-pointer"
                    title="Просмотр точек ТЧХ"
                  >
                    <Eye className="w-3.5 h-3.5 inline" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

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
                  {inspectRow.tempCurve.map((pt) => (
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
