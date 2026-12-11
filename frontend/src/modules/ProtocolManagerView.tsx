import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { FileText, Printer, PlusCircle, Download } from 'lucide-react';
import { Specification, UserAccount } from '../types/morion';
import { archiveApi } from '../api/archive';
import {
  CreateProtocolResult,
  ProtocolDetails,
  ProtocolListItem,
  protocolsApi,
} from '../api/protocols';

interface ProtocolManagerViewProps {
  specs: Specification[];
  currentUser: UserAccount;
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

const PSI_TYPES = ['ПСИ', 'ОТК', 'Паспорт'];

const fmt = (v: number | string | null | undefined, digits = 3): string => {
  if (v === null || v === undefined || v === '') return '-';
  const n = Number(v);
  if (!Number.isFinite(n)) return '-';
  return n.toFixed(digits);
};

export const ProtocolManagerView: React.FC<ProtocolManagerViewProps> = ({
  specs,
  currentUser,
  onLog,
}) => {
  const [tab, setTab] = useState<'create' | 'archive'>('create');
  const [spc, setSpc] = useState<string>(specs[0]?.name ?? '');
  const [mskOptions, setMskOptions] = useState<string[]>([]);
  const [msk, setMsk] = useState<string>('');
  const [numbers, setNumbers] = useState<string>('');
  const [psiType, setPsiType] = useState<string>('ПСИ');
  const [customer, setCustomer] = useState('АО «Морион» (ОТК)');
  const [lotNumber, setLotNumber] = useState('');
  const [notes, setNotes] = useState('Контроль параметров по ТУ выполнен в полном объёме.');

  const [batchStats, setBatchStats] = useState<{ total: number; bad: number } | null>(null);
  const [creating, setCreating] = useState<boolean>(false);

  const [protocols, setProtocols] = useState<ProtocolListItem[]>([]);
  const [activeArchiveId, setActiveArchiveId] = useState<number | null>(null);
  const [details, setDetails] = useState<ProtocolDetails | null>(null);

  /** Опции МСК по выбранной спецификации — каскадный фильтр из /api/archive/cascade. */
  useEffect(() => {
    if (!spc) return;
    (async () => {
      try {
        const opts = await archiveApi.cascade({
          ...emptyFilters,
          spc,
        });
        setMskOptions(opts.msks);
        setMsk((prev) => (opts.msks.includes(prev) ? prev : opts.msks[0] ?? ''));
      } catch (e) {
        onLog('Protocol_Manager', `МСК: ${(e as Error).message}`, 'error');
      }
    })();
  }, [spc, onLog]);

  /** Сводка партии (всего/брак) для полосы «Всего/Годных/Брак» до создания протокола. */
  useEffect(() => {
    if (!spc && !msk) {
      setBatchStats(null);
      return;
    }
    const t = setTimeout(() => {
      (async () => {
        try {
          const filters = { ...emptyFilters, spc: spc || 'Все', msk: msk || 'Все МСК' };
          const all = await archiveApi.search(filters, numbers.trim(), 1, 1);
          const bad =
            numbers.trim().length === 0 && (msk || spc)
              ? (await archiveApi.search({ ...filters, status: 'Брак' }, '', 1, 1)).total
              : 0;
          setBatchStats({ total: all.total, bad });
        } catch {
          setBatchStats(null);
        }
      })();
    }, 400);
    return () => clearTimeout(t);
  }, [spc, msk, numbers]);

  const reloadArchive = useCallback(async () => {
    try {
      const list = await protocolsApi.list({ limit: 200 });
      setProtocols(list.protocols);
      return list.protocols;
    } catch (e) {
      onLog('Protocol_Manager', `Архив: ${(e as Error).message}`, 'error');
      return [];
    }
  }, [onLog]);

  useEffect(() => {
    void reloadArchive();
  }, [reloadArchive]);

  /** Печатная форма выбранного протокола — строки из psi_protokol_archive. */
  useEffect(() => {
    if (activeArchiveId == null) {
      setDetails(null);
      return;
    }
    (async () => {
      try {
        setDetails(await protocolsApi.get(activeArchiveId));
      } catch (e) {
        onLog('Protocol_Manager', `Протокол: ${(e as Error).message}`, 'error');
        setDetails(null);
      }
    })();
  }, [activeArchiveId, onLog]);

  const handleCreate = async () => {
    setCreating(true);
    try {
      const result = await protocolsApi.create({
        msk: msk || null,
        spc: spc || null,
        numbers: numbers.trim() || null,
        psiType,
        customer,
        lotNumber,
        notes,
      });
      onLog(
        'Protocol_Manager',
        `Сформирован протокол ${result.psiType} № ${result.protokolN}: годных ${result.passCount} из ${result.totalCount} (${result.spc}, МСК ${result.msk})`,
        'success'
      );
      const list = await reloadArchive();
      setActiveArchiveId(result.id);
      setTab('archive');
      const created = list.find((p) => p.id === result.id);
      if (created === undefined && list.length > 0) setActiveArchiveId(list[0].id);
    } catch (e) {
      onLog('Protocol_Manager', (e as Error).message, 'error');
    } finally {
      setCreating(false);
    }
  };

  const specObj = specs.find((s) => s.name === spc);
  const previewMeta = useMemo(() => {
    if (details) {
      return {
        title: `Протокол ${details.psiType} № ${details.protokolN}`,
        spc: details.spc,
        msk: details.msk,
        tu: details.tu,
        date: details.date,
        customer: details.customer || '—',
        batch: details.lotNumber || details.makeDate || '—',
        operator: `${currentUser.fName} ${currentUser.nName[0]}.`,
        passCount: details.stats.total['Годные'] ?? details.count,
        failCount: details.stats.total['Брак'] ?? 0,
        totalCount: details.count,
        rows: details.rows,
        columns: details.columns,
        headers: details.headers,
        roundMap: details.roundMap,
      };
    }
    return null;
  }, [details, currentUser]);

  const downloadPdf = (id: number | null) => {
    if (id == null) return;
    const a = document.createElement('a');
    a.href = protocolsApi.pdfUrl(id);
    a.download = `protocol_${id}.pdf`;
    a.click();
    onLog('Protocol_Manager', `PDF протокола № ${id} отправлен в загрузки`, 'success');
  };

  const numericColumns = useMemo(
    () => (previewMeta?.columns ?? []).filter((c) => c !== 'Positions' && c !== 'Numbers' && c !== 'Status'),
    [previewMeta]
  );

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      {/* Left Controls */}
      <aside className="no-print lg:col-span-4 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col gap-2.5 min-h-0 overflow-auto">
        <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
          <span className="text-xs font-semibold text-[#e2e2e2] flex items-center gap-1.5">
            <FileText className="w-4 h-4 text-[#87cefa]" /> Протоколы ПСИ
          </span>
          <div className="flex rounded overflow-hidden border border-[#444]">
            <button
              type="button"
              onClick={() => setTab('create')}
              className={`px-2.5 py-0.5 text-[11px] cursor-pointer ${
                tab === 'create' ? 'bg-[#365b7d] text-white' : 'bg-[#2a2a2a] text-[#bbb]'
              }`}
            >
              Создание
            </button>
            <button
              type="button"
              onClick={() => setTab('archive')}
              className={`px-2.5 py-0.5 text-[11px] cursor-pointer ${
                tab === 'archive' ? 'bg-[#365b7d] text-white' : 'bg-[#2a2a2a] text-[#bbb]'
              }`}
            >
              Архив ({protocols.length})
            </button>
          </div>
        </div>

        {tab === 'create' ? (
          <div className="space-y-2.5 text-xs">
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Спецификация</label>
              <select
                value={spc}
                onChange={(e) => setSpc(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1"
              >
                {specs.filter((s) => !s.deleted).map((s) => (
                  <option key={s.id} value={s.name}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">МСК</label>
              <select
                value={msk}
                onChange={(e) => setMsk(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 font-mono-tech"
              >
                {mskOptions.length === 0 && <option value="">—</option>}
                {mskOptions.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">
                Номера (пусто — вся МСК)
              </label>
              <input
                type="text"
                value={numbers}
                onChange={(e) => setNumbers(e.target.value)}
                placeholder="JN4450 | JN4450,JN4451 | JN4450-JN4460"
                className="w-full bg-[#191919] border border-[#444] rounded px-2 py-1 font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Тип протокола</label>
              <select
                value={psiType}
                onChange={(e) => setPsiType(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1"
              >
                {PSI_TYPES.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Заказчик</label>
              <input
                type="text"
                value={customer}
                onChange={(e) => setCustomer(e.target.value)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2 py-1"
              />
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Номер партии / лот</label>
              <input
                type="text"
                value={lotNumber}
                onChange={(e) => setLotNumber(e.target.value)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2 py-1 font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Примечание</label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2 py-1"
              />
            </div>

            <div className="bg-[#181818] border border-[#333] rounded p-2 font-mono-tech text-[11px] flex justify-between">
              <span>Всего: <strong>{batchStats?.total ?? '—'}</strong></span>
              <span className="text-[#38bd71]">
                Годных: <strong>{batchStats ? batchStats.total - batchStats.bad : '—'}</strong>
              </span>
              <span className="text-[#ff7878]">
                Брак: <strong>{batchStats?.bad ?? '—'}</strong>
              </span>
            </div>

            <button
              type="button"
              disabled={creating}
              onClick={handleCreate}
              className="w-full py-1.5 bg-[#3870a8] hover:bg-[#4283c2] disabled:opacity-50 text-white rounded flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              {creating ? 'Формирование…' : 'Сформировать протокол (PDF + архив)'}
            </button>
            <div className="text-[10px] text-[#777] font-sans">
              В протокол попадают только годные изделия (нормы {specObj ? specObj.name : 'спецификации'}), PDF сохраняется в архив протоколов.
            </div>
          </div>
        ) : (
          <div className="flex-1 overflow-auto border border-[#333] rounded bg-[#181818] divide-y divide-[#262626]">
            {protocols.length === 0 && (
              <div className="p-3 text-[11px] text-[#777] font-sans">
                Архив протоколов пуст — сформируйте первый протокол.
              </div>
            )}
            {protocols.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setActiveArchiveId(p.id)}
                className={`w-full text-left p-2.5 text-xs cursor-pointer ${
                  p.id === activeArchiveId ? 'bg-[#29435c] text-white' : 'hover:bg-[#222]'
                }`}
              >
                <div className="font-semibold">
                  Протокол {p.psiType} № {p.protokolN}
                </div>
                <div className="text-[11px] text-[#aaa] font-mono-tech mt-0.5">
                  {p.spc} · {p.msk} · {p.date}
                </div>
                <div className="text-[11px] mt-0.5">
                  Строк {p.countItems}/{p.totalItems}
                  {p.customer ? ` · ${p.customer}` : ''}
                </div>
              </button>
            ))}
          </div>
        )}
      </aside>

      {/* Right Passport Preview */}
      <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-3 flex flex-col min-h-0">
        <div className="no-print flex items-center justify-between pb-2 mb-2 border-b border-[#333]">
          <span className="text-xs font-semibold text-[#e2e2e2]">
            Предпросмотр паспорта / протокола ПСИ
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!details}
              onClick={() => downloadPdf(details?.id ?? null)}
              className="flex items-center gap-1.5 px-3 py-1 bg-[#38bd71]/20 hover:bg-[#38bd71]/30 disabled:opacity-40 border border-[#38bd71]/40 text-[#9cf2be] text-xs rounded cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" /> Скачать PDF
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="flex items-center gap-1.5 px-3 py-1 bg-[#7fffd4]/20 hover:bg-[#7fffd4]/30 border border-[#7fffd4]/40 text-[#9cfce0] text-xs rounded cursor-pointer"
            >
              <Printer className="w-3.5 h-3.5" /> Печать / PDF
            </button>
          </div>
        </div>

        <div className="print-only-area flex-1 overflow-auto bg-[#171717] border border-[#333] rounded p-4 space-y-3 text-xs">
          {!previewMeta && (
            <div className="p-6 text-center text-[#777] font-sans">
              Выберите протокол из архива (или сформируйте новый), чтобы увидеть печатную форму
              с QR-кодом, нормами и результатами измерений.
            </div>
          )}
          {previewMeta && (
            <>
              <div className="flex items-start justify-between border-b border-[#3c3c3c] pb-3">
                <div>
                  <div className="text-base font-bold text-white">{previewMeta.title}</div>
                  <div className="text-[#9e9e9e] mt-0.5">
                    Спецификация: <strong className="text-[#e0e0e0]">{previewMeta.spc}</strong> ·
                    МСК: <strong className="font-mono-tech text-[#e0e0e0]">{previewMeta.msk}</strong> ·
                    ТУ: <strong>{previewMeta.tu}</strong> · QR: <strong>№ {details?.id}</strong>
                  </div>
                </div>
                <img
                  src="/assets/Morion_logo.png"
                  alt="Morion"
                  className="h-8 bg-white/90 px-2 py-0.5 rounded-xs"
                />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 bg-[#1f1f1f] p-2.5 rounded border border-[#303030]">
                <div>Дата: <strong>{previewMeta.date}</strong></div>
                <div>Партия/лот: <strong>{previewMeta.batch}</strong></div>
                <div>Заказчик: <strong>{previewMeta.customer}</strong></div>
                <div>Исполнитель: <strong>{previewMeta.operator}</strong></div>
              </div>

              {details && (
                <div className="bg-[#191919] border border-[#323232] rounded px-2.5 py-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] font-mono-tech">
                  <span className="font-sans font-semibold text-[#87cefa]">Нормы:</span>
                  {Object.entries(details.norms)
                    .filter(([, n]) => n.use)
                    .map(([k, n]) => (
                      <span key={k} className="text-[#c0c0c0]">
                        {k}: [{n.min ?? '−∞'}..{n.max ?? '+∞'}]
                      </span>
                    ))}
                </div>
              )}

              <table className="w-full text-xs font-mono-tech border-collapse border border-[#333]">
                <thead className="bg-[#282828] text-[#ccc]">
                  <tr>
                    <th className="px-2 py-1 text-left border-b border-[#3a3a3a]">№</th>
                    <th className="px-2 py-1 text-left border-b border-[#3a3a3a]">Номер резонатора</th>
                    {numericColumns.map((c) => (
                      <th key={c} className="px-2 py-1 text-right border-b border-[#3a3a3a]">
                        {previewMeta?.headers?.[c] ?? c}
                      </th>
                    ))}
                    <th className="px-2 py-1 text-center border-b border-[#3a3a3a]">Заключение</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#282828]">
                  {(previewMeta?.rows ?? []).map((row, i) => {
                    const colIdx = (name: string) => previewMeta?.columns.indexOf(name) ?? -1;
                    const nIdx = colIdx('Numbers');
                    const statusIdx = colIdx('Status');
                    const status = String(row[statusIdx] ?? '');
                    return (
                      <tr key={String(row[0])}>
                        <td className="px-2 py-1 text-[#888]">{i + 1}</td>
                        <td className="px-2 py-1 text-white">{String(row[nIdx] ?? '')}</td>
                        {numericColumns.map((c) => {
                          const idx = colIdx(c);
                          const value = idx >= 0 ? row[idx] : null;
                          const digits = previewMeta?.roundMap?.[c] ?? 3;
                          return (
                            <td key={c} className="px-2 py-1 text-right">{fmt(value, digits)}</td>
                          );
                        })}
                        <td className="px-2 py-1 text-center font-sans">
                          <span className={status === 'Годен' ? 'text-[#38bd71]' : 'text-[#ff7878]'}>
                            {status}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>

              {details && (
                <div className="text-[11px] font-mono-tech text-[#9e9e9e]">
                  Итог: годных <strong className="text-[#38bd71]">{previewMeta.passCount}</strong>,
                  брак <strong className="text-[#ff7878]">{previewMeta.failCount}</strong>, всего{' '}
                  <strong>{previewMeta.totalCount}</strong>.
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </div>
  );
};

const emptyFilters = {
  source: 'Все',
  rtype: 'Все',
  spc: 'Все',
  msk: 'Все МСК',
  date: 'Все даты',
  file: 'Все файлы',
  status: 'Все',
};
