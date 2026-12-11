import React, { useEffect, useMemo, useState } from 'react';
import { FileSliders, Plus, Save, Trash2, RotateCcw, Eye, Copy } from 'lucide-react';
import { Specification, SpecLogEntry, UserAccount } from '../types/morion';
import { TEMP_PROFILES } from '../data/mockDatabase';

interface SpecEditorViewProps {
  specs: Specification[];
  logs: SpecLogEntry[];
  currentUser: UserAccount;
  /** Создание/обновление через backend; возвращает сохранённую запись (с реальным ID) или null. */
  onSaveSpec: (
    spec: Specification,
    action: 'UPDATE' | 'CREATE',
    changes: string
  ) => Promise<Specification | null>;
  /** Корзина (deleted=true) / восстановление через backend. */
  onToggleDeleteSpec: (specId: number, deleted: boolean) => Promise<void>;
  onLog: (module: string, msg: string, level?: 'info' | 'warn' | 'error' | 'success') => void;
}

type EditorTab = 'main' | 'tolerances' | 'tch' | 'options' | 'journal';

/** Пустая спецификация для «Новая», когда список ещё пуст. */
function blankSpec(): Specification {
  return {
    id: 0,
    name: 'Новая_спецификация',
    nameR: '',
    spcCode: '',
    nominal: '',
    nominalHz: 0,
    profile: TEMP_PROFILES[0]?.name ?? '',
    loadType: 'Последовательный (Fs)',
    loadValuePf: 0,
    tu: '',
    corpus: '',
    powerUw: 0,
    garmonica: 1,
    tNastr: 25,
    tMinLimit: -60,
    tMaxLimit: 85,
    polyDegree: 3,
    norms: {},
    bdSave: true,
    printProtocol: false,
    printGraph: false,
    anomalFilter: true,
    spurUse: false,
    deleted: false,
  };
}

export const SpecEditorView: React.FC<SpecEditorViewProps> = ({
  specs,
  logs,
  onSaveSpec,
  onToggleDeleteSpec,
  onLog,
}) => {
  const [search, setSearch] = useState('');
  const [showTrash, setShowTrash] = useState(false);
  const [selectedId, setSelectedId] = useState<number>(specs[0]?.id ?? 1);
  const [activeTab, setActiveTab] = useState<EditorTab>('main');
  const [previewSpec, setPreviewSpec] = useState<Specification | null>(null);
  const [busy, setBusy] = useState(false);

  const visibleSpecs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return specs.filter((s) => {
      if (!!s.deleted !== showTrash) return false;
      if (!q) return true;
      return (
        s.name.toLowerCase().includes(q) ||
        s.nameR.toLowerCase().includes(q) ||
        s.spcCode.toLowerCase().includes(q)
      );
    });
  }, [specs, search, showTrash]);

  const original = useMemo(
    () => specs.find((s) => s.id === selectedId) ?? visibleSpecs[0] ?? specs[0],
    [specs, selectedId, visibleSpecs]
  );

  const [draft, setDraft] = useState<Specification | null>(original ? structuredClone(original) : null);

  useEffect(() => {
    if (original) setDraft(structuredClone(original));
  }, [original?.id]);

  const handleCreateNew = async (cloneFromCurrent: boolean) => {
    if (busy) return;
    setBusy(true);
    try {
      const nextId = Math.max(0, ...specs.map((s) => s.id)) + 1;
      const base =
        cloneFromCurrent && draft
          ? structuredClone(draft)
          : specs.length > 0
            ? structuredClone(specs[0])
            : blankSpec();
      base.id = 0; // ID назначает сервер
      base.name = cloneFromCurrent
        ? `${base.name}_COPY_${nextId}`
        : base.name === 'Новая_спецификация'
          ? `Новая_спецификация_${nextId}`
          : `${base.name}_COPY_${nextId}`;
      base.spcCode = `SPC-${nextId}`;
      base.deleted = false;
      const changes = cloneFromCurrent
        ? `Клонирована из ${draft?.name ?? 'текущей'}`
        : 'Создана новая спецификация';
      const saved = await onSaveSpec(base, 'CREATE', changes);
      if (saved) {
        setSelectedId(saved.id);
        setShowTrash(false);
        onLog('SpecEditor', `Создана спецификация ${saved.name}`, 'success');
      }
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async () => {
    if (!draft || !original || busy) return;
    const diffs: string[] = [];
    if (draft.tu !== original.tu) diffs.push(`ТУ: ${original.tu} → ${draft.tu}`);
    if (draft.profile !== original.profile) diffs.push(`Профиль: ${original.profile} → ${draft.profile}`);
    if (draft.polyDegree !== original.polyDegree) diffs.push(`Полином: ${original.polyDegree} → ${draft.polyDegree}`);
    for (const k of Object.keys(draft.norms)) {
      const a = original.norms[k];
      const b = draft.norms[k];
      if (!a || a.min !== b.min || a.max !== b.max || a.use !== b.use) {
        diffs.push(`${k}: [${b.min ?? '-'}..${b.max ?? '-'}] (${b.use ? 'вкл' : 'выкл'})`);
      }
    }
    const summary = diffs.length > 0 ? diffs.join('; ') : 'Сохранены параметры формы';
    setBusy(true);
    try {
      const saved = await onSaveSpec(draft, 'UPDATE', summary);
      if (saved) {
        onLog('SpecEditor', `Спецификация «${saved.name}» сохранена (${summary})`, 'success');
      }
    } finally {
      setBusy(false);
    }
  };

  const handleToggleDelete = async (deleted: boolean) => {
    if (!draft || busy) return;
    setBusy(true);
    try {
      await onToggleDeleteSpec(draft.id, deleted);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      {/* LEFT: Список спецификаций */}
      <aside className="lg:col-span-4 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col gap-2 min-h-0">
        <div className="flex items-center justify-between border-b border-[#333] pb-1.5">
          <span className="text-xs font-semibold text-[#e2e2e2] flex items-center gap-1.5">
            <FileSliders className="w-4 h-4 text-[#87cefa]" />
            <span>{showTrash ? 'Корзина спецификаций' : 'Спецификации'}</span>
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => void handleCreateNew(false)}
              disabled={busy}
              className="px-2 py-0.5 bg-[#3870a8] hover:bg-[#4283c2] text-white text-[11px] rounded flex items-center gap-1 cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
            >
              <Plus className="w-3 h-3" /> Новая
            </button>
            <button
              type="button"
              onClick={() => void handleCreateNew(true)}
              title="Клонировать выбранную"
              disabled={busy}
              className="px-2 py-0.5 bg-[#333] hover:bg-[#444] text-[#ddd] text-[11px] rounded flex items-center gap-1 cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
            >
              <Copy className="w-3 h-3" /> Копия
            </button>
          </div>
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Поиск по названию, типу, коду..."
            className="flex-1 bg-[#1a1a1a] border border-[#444] rounded px-2 py-1 text-xs"
          />
          <button
            type="button"
            onClick={() => setShowTrash((v) => !v)}
            className={`px-2 py-1 text-[11px] rounded border cursor-pointer ${
              showTrash
                ? 'bg-[#6b2f2f] border-[#a54c4c] text-white'
                : 'bg-[#2a2a2a] border-[#444] text-[#bbb]'
            }`}
          >
            {showTrash ? 'Активные' : 'Корзина'}
          </button>
        </div>

        <div className="flex-1 overflow-auto border border-[#333] rounded bg-[#181818]">
          <table className="w-full text-xs border-collapse">
            <thead className="bg-[#292929] text-[#bbb] sticky top-0">
              <tr>
                <th className="text-left px-2 py-1.5">Название</th>
                <th className="text-left px-2 py-1.5">Тип</th>
                <th className="text-left px-2 py-1.5">Номинал</th>
                <th className="text-center px-2 py-1.5">Форма</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#252525]">
              {visibleSpecs.map((s) => (
                <tr
                  key={s.id}
                  onClick={() => setSelectedId(s.id)}
                  className={`cursor-pointer ${
                    s.id === original?.id ? 'bg-[#29435c] text-white' : 'hover:bg-[#222]'
                  }`}
                >
                  <td className="px-2 py-1.5 font-medium">{s.name}</td>
                  <td className="px-2 py-1.5 text-[#aaa]">{s.nameR}</td>
                  <td className="px-2 py-1.5 font-mono-tech text-[11px]">{s.nominal}</td>
                  <td className="px-2 py-1.5 text-center">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setPreviewSpec(s);
                      }}
                      className="text-[#87cefa] hover:text-white cursor-pointer"
                      title="Быстрый просмотр (как в измерениях)"
                    >
                      <Eye className="w-3.5 h-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="text-[11px] text-[#888]">
          Найдено записей: {visibleSpecs.length}
        </div>
      </aside>

      {/* RIGHT: Редактор */}
      <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col min-h-0">
        {draft ? (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 pb-2 mb-2 border-b border-[#333]">
              <div>
                <div className="text-sm font-semibold text-white">
                  {draft.name}{' '}
                  <span className="text-xs font-mono-tech text-[#87cefa]">({draft.spcCode})</span>
                </div>
                <div className="text-[11px] text-[#9e9e9e]">
                  {draft.tu} · {draft.loadType}
                </div>
              </div>

              <div className="flex items-center gap-2">
                {!draft.deleted ? (
                  <>
                    <button
                      type="button"
                      onClick={() => void handleSave()}
                      disabled={busy}
                      className="flex items-center gap-1.5 px-3 py-1 bg-[#38bd71]/25 hover:bg-[#38bd71]/35 border border-[#38bd71]/50 text-[#aef5cb] text-xs rounded cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
                    >
                      <Save className="w-3.5 h-3.5" /> Сохранить
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleToggleDelete(true)}
                      disabled={busy}
                      className="flex items-center gap-1 px-2.5 py-1 bg-[#ff0000]/20 hover:bg-[#ff0000]/30 border border-[#ff0000]/40 text-[#ffb0b0] text-xs rounded cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> В корзину
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => void handleToggleDelete(false)}
                    disabled={busy}
                    className="flex items-center gap-1 px-2.5 py-1 bg-[#87cefa]/20 hover:bg-[#87cefa]/30 border border-[#87cefa]/40 text-[#bce3fc] text-xs rounded cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Восстановить
                  </button>
                )}
              </div>
            </div>

            {/* Section Tabs */}
            <div className="flex flex-wrap gap-1 border-b border-[#333] pb-2 mb-3">
              {[
                { id: 'main', label: 'Основное' },
                { id: 'tolerances', label: 'Допуска и нормы' },
                { id: 'tch', label: 'Параметры ТЧХ и АЧХ' },
                { id: 'options', label: 'Опции вывода' },
                { id: 'journal', label: `Журнал изменений (${logs.length})` },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id as EditorTab)}
                  className={`px-3 py-1 text-xs rounded-xs border cursor-pointer ${
                    activeTab === t.id
                      ? 'bg-[#365b7d] border-[#588ec2] text-white'
                      : 'bg-[#2a2a2a] border-[#3d3d3d] text-[#bbb] hover:bg-[#333]'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-auto pr-1">
              {activeTab === 'main' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Название спецификации</label>
                    <input
                      type="text"
                      value={draft.name}
                      onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Тип резонатора (NameR)</label>
                    <input
                      type="text"
                      value={draft.nameR}
                      onChange={(e) => setDraft({ ...draft, nameR: e.target.value })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Код спецификации</label>
                    <input
                      type="text"
                      value={draft.spcCode}
                      onChange={(e) => setDraft({ ...draft, spcCode: e.target.value })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">ТУ</label>
                    <input
                      type="text"
                      value={draft.tu}
                      onChange={(e) => setDraft({ ...draft, tu: e.target.value })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Номинал</label>
                    <input
                      type="text"
                      value={draft.nominal}
                      onChange={(e) => setDraft({ ...draft, nominal: e.target.value })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Температурный профиль</label>
                    <select
                      value={draft.profile}
                      onChange={(e) => setDraft({ ...draft, profile: e.target.value })}
                      className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2.5 py-1.5"
                    >
                      {TEMP_PROFILES.map((p) => (
                        <option key={p.name} value={p.name}>{p.name}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Тип измерения</label>
                    <select
                      value={draft.loadType}
                      onChange={(e) => setDraft({ ...draft, loadType: e.target.value })}
                      className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2.5 py-1.5"
                    >
                      <option value="Последовательный (Fs)">Последовательный (Fs)</option>
                      <option value="Нагрузочный (FL)">Нагрузочный (FL)</option>
                    </select>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-[#9e9e9e] mb-1">Ёмкость, пФ</label>
                      <input
                        type="number"
                        value={draft.loadValuePf}
                        onChange={(e) =>
                          setDraft({ ...draft, loadValuePf: Number(e.target.value) })
                        }
                        className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                      />
                    </div>
                    <div>
                      <label className="block text-[#9e9e9e] mb-1">Мощность, uW</label>
                      <input
                        type="number"
                        value={draft.powerUw}
                        onChange={(e) =>
                          setDraft({ ...draft, powerUw: Number(e.target.value) })
                        }
                        className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                      />
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'tolerances' && (
                <table className="w-full text-xs font-mono-tech border-collapse border border-[#333]">
                  <thead className="bg-[#292929] text-[#bbb]">
                    <tr>
                      <th className="px-2 py-1.5 text-left">Параметр</th>
                      <th className="px-2 py-1.5 text-center">Использовать</th>
                      <th className="px-2 py-1.5 text-right">Минимум</th>
                      <th className="px-2 py-1.5 text-right">Максимум</th>
                      <th className="px-2 py-1.5 text-center">Код брака</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#282828] bg-[#181818]">
                    {Object.entries(draft.norms).map(([k, n]) => (
                      <tr key={k}>
                        <td className="px-2 py-1.5 font-sans font-medium text-white">{k}</td>
                        <td className="px-2 py-1.5 text-center">
                          <input
                            type="checkbox"
                            checked={n.use}
                            onChange={(e) =>
                              setDraft({
                                ...draft,
                                norms: {
                                  ...draft.norms,
                                  [k]: { ...n, use: e.target.checked },
                                },
                              })
                            }
                          />
                        </td>
                        <td className="px-2 py-1.5 text-right">
                          <input
                            type="number"
                            step="0.1"
                            value={n.min ?? ''}
                            onChange={(e) =>
                              setDraft({
                                ...draft,
                                norms: {
                                  ...draft.norms,
                                  [k]: {
                                    ...n,
                                    min: e.target.value === '' ? null : Number(e.target.value),
                                  },
                                },
                              })
                            }
                            className="w-24 bg-[#252525] border border-[#444] rounded px-2 py-0.5 text-right"
                          />
                        </td>
                        <td className="px-2 py-1.5 text-right">
                          <input
                            type="number"
                            step="0.1"
                            value={n.max ?? ''}
                            onChange={(e) =>
                              setDraft({
                                ...draft,
                                norms: {
                                  ...draft.norms,
                                  [k]: {
                                    ...n,
                                    max: e.target.value === '' ? null : Number(e.target.value),
                                  },
                                },
                              })
                            }
                            className="w-24 bg-[#252525] border border-[#444] rounded px-2 py-0.5 text-right"
                          />
                        </td>
                        <td className="px-2 py-1.5 text-center">
                          <input
                            type="text"
                            value={n.code ?? ''}
                            onChange={(e) =>
                              setDraft({
                                ...draft,
                                norms: {
                                  ...draft.norms,
                                  [k]: { ...n, code: e.target.value },
                                },
                              })
                            }
                            className="w-16 bg-[#252525] border border-[#444] rounded px-1.5 py-0.5 text-center"
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              {activeTab === 'tch' && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Опорная T, °C</label>
                    <input
                      type="number"
                      value={draft.tNastr}
                      onChange={(e) => setDraft({ ...draft, tNastr: Number(e.target.value) })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">T мин, °C</label>
                    <input
                      type="number"
                      value={draft.tMinLimit}
                      onChange={(e) => setDraft({ ...draft, tMinLimit: Number(e.target.value) })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">T макс, °C</label>
                    <input
                      type="number"
                      value={draft.tMaxLimit}
                      onChange={(e) => setDraft({ ...draft, tMaxLimit: Number(e.target.value) })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Степень полинома</label>
                    <select
                      value={draft.polyDegree}
                      onChange={(e) => setDraft({ ...draft, polyDegree: Number(e.target.value) })}
                      className="w-full bg-[#2a2a2a] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    >
                      {[2, 3, 4, 5].map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Гармоника</label>
                    <input
                      type="number"
                      value={draft.garmonica}
                      onChange={(e) => setDraft({ ...draft, garmonica: Number(e.target.value) })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                  <div>
                    <label className="block text-[#9e9e9e] mb-1">Порог АЧХ (Spur), дБ</label>
                    <input
                      type="number"
                      step="0.1"
                      value={draft.spurMaxDb ?? 3.0}
                      onChange={(e) => setDraft({ ...draft, spurMaxDb: Number(e.target.value) })}
                      className="w-full bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 font-mono-tech"
                    />
                  </div>
                </div>
              )}

              {activeTab === 'options' && (
                <div className="grid grid-cols-2 gap-3 text-xs">
                  {[
                    { key: 'bdSave', label: 'Вносить измерения в БД' },
                    { key: 'printProtocol', label: 'Печать протокола ПСИ' },
                    { key: 'printGraph', label: 'Печать графиков ТЧХ' },
                    { key: 'anomalFilter', label: 'Отбраковка аномальных точек' },
                    { key: 'spurUse', label: 'Контроль нежелательных резонансов (Spur)' },
                  ].map((opt) => (
                    <label
                      key={opt.key}
                      className="flex items-center gap-2 bg-[#1a1a1a] border border-[#333] rounded p-2.5 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={Boolean(draft[opt.key as keyof Specification])}
                        onChange={(e) =>
                          setDraft({ ...draft, [opt.key]: e.target.checked })
                        }
                      />
                      <span>{opt.label}</span>
                    </label>
                  ))}
                </div>
              )}

              {activeTab === 'journal' && (
                <div className="border border-[#333] rounded overflow-auto">
                  <table className="w-full text-xs font-mono-tech border-collapse">
                    <thead className="bg-[#292929] text-[#bbb]">
                      <tr>
                        <th className="px-2 py-1.5 text-left">Дата/время</th>
                        <th className="px-2 py-1.5 text-left">Действие</th>
                        <th className="px-2 py-1.5 text-left">Спецификация</th>
                        <th className="px-2 py-1.5 text-left">Пользователь</th>
                        <th className="px-2 py-1.5 text-left">Изменения</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#252525] bg-[#181818]">
                      {logs.map((l) => (
                        <tr key={l.id}>
                          <td className="px-2 py-1 text-[#999]">{l.dateTime}</td>
                          <td className="px-2 py-1 text-[#87cefa]">{l.action}</td>
                          <td className="px-2 py-1 font-sans">{l.specName}</td>
                          <td className="px-2 py-1">{l.userLogin}</td>
                          <td className="px-2 py-1 font-sans text-[#ccc]">{l.changes}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="text-xs text-[#888] p-4">Выберите спецификацию слева.</div>
        )}
      </section>

      {/* Quick Preview Modal (matching spec_editor/quick_preview) */}
      {previewSpec && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <div className="bg-[#212121] border border-[#4a4a4a] rounded max-w-lg w-full overflow-hidden">
            <div className="bg-[#2c445c] px-3 py-2 flex items-center justify-between text-xs font-semibold text-white">
              <span>Форма спецификации: {previewSpec.name}</span>
              <button
                type="button"
                onClick={() => setPreviewSpec(null)}
                className="px-2 py-0.5 bg-[#1b2b3a] rounded cursor-pointer"
              >
                Закрыть
              </button>
            </div>
            <div className="p-3 space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-1.5 bg-[#191919] p-2 rounded border border-[#333]">
                <div>Номинал: <strong className="font-mono-tech">{previewSpec.nominal}</strong></div>
                <div>Профиль: <strong>{previewSpec.profile}</strong></div>
                <div>Тип измерения: <strong>{previewSpec.loadType}</strong></div>
                <div>Ёмкость: <strong className="font-mono-tech">{previewSpec.loadValuePf} пФ</strong></div>
                <div>Тип резонатора: <strong>{previewSpec.nameR}</strong></div>
                <div>ТУ: <strong>{previewSpec.tu}</strong></div>
              </div>
              <table className="w-full text-xs font-mono-tech border border-[#333]">
                <thead className="bg-[#2a2a2a] text-[#bbb]">
                  <tr>
                    <th className="px-2 py-1 text-left">Параметр</th>
                    <th className="px-2 py-1 text-right">Минимум</th>
                    <th className="px-2 py-1 text-right">Максимум</th>
                    <th className="px-2 py-1 text-center">Код</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#292929] bg-[#181818]">
                  {Object.entries(previewSpec.norms)
                    .filter(([, v]) => v.use)
                    .map(([k, v]) => (
                      <tr key={k}>
                        <td className="px-2 py-1 font-sans">{k}</td>
                        <td className="px-2 py-1 text-right">{v.min ?? '—'}</td>
                        <td className="px-2 py-1 text-right">{v.max ?? '—'}</td>
                        <td className="px-2 py-1 text-center text-[#f0c05a]">{v.code ?? '—'}</td>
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
