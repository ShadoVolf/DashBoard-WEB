import React, { useMemo, useState } from 'react';
import { FileText, Printer, PlusCircle } from 'lucide-react';
import { ProtocolRecord, ResonatorRecord, Specification, UserAccount } from '../types/morion';

interface ProtocolManagerViewProps {
  records: ResonatorRecord[];
  specs: Specification[];
  protocols: ProtocolRecord[];
  currentUser: UserAccount;
  onCreateProtocol: (p: ProtocolRecord) => void;
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

export const ProtocolManagerView: React.FC<ProtocolManagerViewProps> = ({
  records,
  specs,
  protocols,
  currentUser,
  onCreateProtocol,
  onLog,
}) => {
  const [tab, setTab] = useState<'create' | 'archive'>('create');
  const [spc, setSpc] = useState<string>(specs[0]?.name ?? 'Etalon');
  const [msk, setMsk] = useState<string>('826-88*');
  const [customer, setCustomer] = useState('АО «Морион» (ОТК)');
  const [batch, setBatch] = useState('Партия 826-88');
  const [notes, setNotes] = useState('Контроль параметров по ТУ выполнен в полном объёме.');
  const [activeArchiveId, setActiveArchiveId] = useState<number>(protocols[0]?.id ?? 101);

  const mskOptions = useMemo(() => {
    const set = new Set(records.filter((r) => r.spc === spc).map((r) => r.msk));
    return Array.from(set);
  }, [records, spc]);

  const batchRecords = useMemo(
    () => records.filter((r) => r.spc === spc && (mskOptions.includes(msk) ? r.msk === msk : true)),
    [records, spc, msk, mskOptions]
  );

  const specObj = specs.find((s) => s.name === spc);
  const passCount = batchRecords.filter((r) => r.status === 'Годен').length;
  const failCount = batchRecords.length - passCount;

  const handleSaveProtocol = () => {
    const nextId = Math.max(100, ...protocols.map((p) => p.id)) + 1;
    const newProt: ProtocolRecord = {
      id: nextId,
      title: `Протокол ПСИ № 2026-${nextId}`,
      spc,
      msk: mskOptions.includes(msk) ? msk : (mskOptions[0] ?? '—'),
      date: new Date().toLocaleDateString('ru-RU'),
      customer,
      tu: specObj?.tu ?? '',
      batch,
      operator: `${currentUser.fName} ${currentUser.nName[0]}.`,
      totalCount: batchRecords.length,
      passCount,
      failCount,
      resonatorIds: batchRecords.map((r) => r.id),
      notes,
    };
    onCreateProtocol(newProt);
    setActiveArchiveId(nextId);
    setTab('archive');
    onLog('Protocol_Manager', `Сформирован ${newProt.title} (${newProt.totalCount} шт.)`, 'success');
  };

  const selectedArchive = protocols.find((p) => p.id === activeArchiveId) ?? protocols[0];
  const archiveRows = useMemo(() => {
    if (!selectedArchive) return [];
    const idSet = new Set(selectedArchive.resonatorIds);
    return records.filter((r) => idSet.has(r.id));
  }, [selectedArchive, records]);

  const previewMeta =
    tab === 'create'
      ? {
          title: `Проект протокола ПСИ — ${spc}`,
          spc,
          msk: mskOptions.includes(msk) ? msk : mskOptions[0] ?? '—',
          date: new Date().toLocaleDateString('ru-RU'),
          customer,
          tu: specObj?.tu ?? '',
          batch,
          operator: `${currentUser.fName} ${currentUser.nName[0]}.`,
          totalCount: batchRecords.length,
          passCount,
          failCount,
          notes,
          rows: batchRecords,
        }
      : {
          title: selectedArchive?.title ?? 'Протокол',
          spc: selectedArchive?.spc ?? '',
          msk: selectedArchive?.msk ?? '',
          date: selectedArchive?.date ?? '',
          customer: selectedArchive?.customer ?? '',
          tu: selectedArchive?.tu ?? '',
          batch: selectedArchive?.batch ?? '',
          operator: selectedArchive?.operator ?? '',
          totalCount: selectedArchive?.totalCount ?? 0,
          passCount: selectedArchive?.passCount ?? 0,
          failCount: selectedArchive?.failCount ?? 0,
          notes: selectedArchive?.notes ?? '',
          rows: archiveRows,
        };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      {/* Left Controls */}
      <aside className="no-print lg:col-span-4 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col gap-2.5 min-h-0">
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
                value={mskOptions.includes(msk) ? msk : mskOptions[0] ?? ''}
                onChange={(e) => setMsk(e.target.value)}
                className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2 py-1 font-mono-tech"
              >
                {mskOptions.map((m) => (
                  <option key={m} value={m}>{m}</option>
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
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Номер партии</label>
              <input
                type="text"
                value={batch}
                onChange={(e) => setBatch(e.target.value)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2 py-1"
              />
            </div>
            <div>
              <label className="block text-[11px] text-[#9e9e9e] mb-0.5">Примечание</label>
              <textarea
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full bg-[#191919] border border-[#444] rounded px-2 py-1"
              />
            </div>

            <div className="bg-[#181818] border border-[#333] rounded p-2 font-mono-tech text-[11px] flex justify-between">
              <span>Всего: <strong>{batchRecords.length}</strong></span>
              <span className="text-[#38bd71]">Годных: <strong>{passCount}</strong></span>
              <span className="text-[#ff7878]">Брак: <strong>{failCount}</strong></span>
            </div>

            <button
              type="button"
              onClick={handleSaveProtocol}
              className="w-full py-1.5 bg-[#3870a8] hover:bg-[#4283c2] text-white rounded flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <PlusCircle className="w-3.5 h-3.5" /> Сохранить протокол в архив
            </button>
          </div>
        ) : (
          <div className="flex-1 overflow-auto border border-[#333] rounded bg-[#181818] divide-y divide-[#262626]">
            {protocols.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setActiveArchiveId(p.id)}
                className={`w-full text-left p-2.5 text-xs cursor-pointer ${
                  p.id === selectedArchive?.id ? 'bg-[#29435c] text-white' : 'hover:bg-[#222]'
                }`}
              >
                <div className="font-semibold">{p.title}</div>
                <div className="text-[11px] text-[#aaa] font-mono-tech mt-0.5">
                  {p.spc} · {p.msk} · {p.date}
                </div>
                <div className="text-[11px] mt-0.5">
                  Годных {p.passCount}/{p.totalCount}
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
          <button
            type="button"
            onClick={() => window.print()}
            className="flex items-center gap-1.5 px-3 py-1 bg-[#7fffd4]/20 hover:bg-[#7fffd4]/30 border border-[#7fffd4]/40 text-[#9cfce0] text-xs rounded cursor-pointer"
          >
            <Printer className="w-3.5 h-3.5" /> Печать / PDF
          </button>
        </div>

        <div className="print-only-area flex-1 overflow-auto bg-[#171717] border border-[#333] rounded p-4 space-y-3 text-xs">
          <div className="flex items-start justify-between border-b border-[#3c3c3c] pb-3">
            <div>
              <div className="text-base font-bold text-white">{previewMeta.title}</div>
              <div className="text-[#9e9e9e] mt-0.5">
                Спецификация: <strong className="text-[#e0e0e0]">{previewMeta.spc}</strong> ·
                МСК: <strong className="font-mono-tech text-[#e0e0e0]">{previewMeta.msk}</strong> ·
                ТУ: <strong>{previewMeta.tu}</strong>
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
            <div>Партия: <strong>{previewMeta.batch}</strong></div>
            <div>Заказчик: <strong>{previewMeta.customer}</strong></div>
            <div>Исполнитель: <strong>{previewMeta.operator}</strong></div>
          </div>

          <div className="text-[#c0c0c0] italic">{previewMeta.notes}</div>

          <table className="w-full text-xs font-mono-tech border-collapse border border-[#333]">
            <thead className="bg-[#282828] text-[#ccc]">
              <tr>
                <th className="px-2 py-1 text-left border-b border-[#3a3a3a]">№</th>
                <th className="px-2 py-1 text-left border-b border-[#3a3a3a]">Номер резонатора</th>
                <th className="px-2 py-1 text-right border-b border-[#3a3a3a]">Fr, ppm</th>
                <th className="px-2 py-1 text-right border-b border-[#3a3a3a]">R, Ом</th>
                <th className="px-2 py-1 text-right border-b border-[#3a3a3a]">C0, пФ</th>
                <th className="px-2 py-1 text-right border-b border-[#3a3a3a]">Q, k</th>
                <th className="px-2 py-1 text-right border-b border-[#3a3a3a]">Fptp</th>
                <th className="px-2 py-1 text-right border-b border-[#3a3a3a]">Mono</th>
                <th className="px-2 py-1 text-center border-b border-[#3a3a3a]">Заключение</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#282828]">
              {previewMeta.rows.map((r, i) => (
                <tr key={r.id}>
                  <td className="px-2 py-1 text-[#888]">{i + 1}</td>
                  <td className="px-2 py-1 text-white">{r.nRaw}</td>
                  <td className="px-2 py-1 text-right">{r.Fr.toFixed(2)}</td>
                  <td className="px-2 py-1 text-right">{r.R.toFixed(2)}</td>
                  <td className="px-2 py-1 text-right">{r.C0.toFixed(2)}</td>
                  <td className="px-2 py-1 text-right">{r.Q.toFixed(1)}</td>
                  <td className="px-2 py-1 text-right">{r.Fptp.toFixed(2)}</td>
                  <td className="px-2 py-1 text-right">{r.Mono.toFixed(2)}</td>
                  <td className="px-2 py-1 text-center font-sans">
                    <span className={r.status === 'Годен' ? 'text-[#38bd71]' : 'text-[#ff7878]'}>
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
