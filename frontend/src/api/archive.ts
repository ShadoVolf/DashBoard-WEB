/** Клиент модуля «Архив БД»: /api/archive (issue #13/#14). */

import { apiGet, apiPost } from './client';

/** Запись архива (строка psidata) — статус пересчитан по нормам спецификации на сервере. */
export interface ArchiveRecord {
  id: number;
  measureId: number;
  source: 'Основная' | 'Временная' | 'Архивная';
  slotId: number;
  slotName: string;
  resonatorType: string;
  spc: string;
  msk: string;
  date: string;
  file: string;
  nRaw: string;
  position: number;
  Fr: number;
  Fs: number;
  FL: number;
  R: number;
  C0: number;
  C1: number;
  L1: number;
  Q: number;
  Fmax: number;
  Fmin: number;
  Fptp: number;
  Mono: number;
  MonoT: number;
  Slope: number;
  TurnOver: number;
  Rb: number;
  RcRb: number;
  Spur: number;
  status: 'Годен' | 'Брак';
  defectCode: string | null;
  badParams: string[];
}

export interface ArchiveFilters {
  source: string;
  rtype: string;
  spc: string;
  msk: string;
  date: string;
  file: string;
  measureId?: number | null;
  status: string;
}

export interface CascadeOptions {
  sources: string[];
  types: string[];
  specs: string[];
  msks: string[];
  dates: string[];
  files: string[];
}

export interface ArchiveSearchResult {
  total: number;
  page: number;
  pageSize: number;
  pages: number;
  rows: ArchiveRecord[];
}

export interface TempPointRow {
  temp: number;
  fPpm: number;
  flPpm: number;
  rOhm: number;
  qK: number;
  c0Pf: number;
  rbOhm: number;
}

export interface TempTableRecord extends ArchiveRecord {
  points: TempPointRow[];
}

export interface ArchiveActionEntry {
  id: number;
  action: string;
  msk: string | null;
  measureId: number | null;
  numbers: string;
  rowsMain: number;
  rowsTemp: number;
  operator: string;
  actionDate: string;
  status: string;
  restored: boolean;
  notes: string;
}

export interface DeletedLogEntry {
  id: number;
  measureId: number | null;
  msk: string;
  n: string;
  operator: string;
  deletedAt: string;
  restored: boolean;
}

function queryOf(filters: ArchiveFilters, numbers?: string): string {
  const p = new URLSearchParams({
    source: filters.source,
    rtype: filters.rtype,
    spc: filters.spc,
    msk: filters.msk,
    date: filters.date,
    file: filters.file,
    status: filters.status,
  });
  if (filters.measureId != null) p.set('measureId', String(filters.measureId));
  if (numbers) p.set('numbers', numbers);
  return p.toString();
}

export const archiveApi = {
  /** Опции каскадных фильтров (ленивая загрузка уровней на сервере). */
  cascade: (filters: ArchiveFilters): Promise<CascadeOptions> =>
    apiGet(`/api/archive/cascade?${queryOf(filters)}`),

  /** Поиск записей: каскад + номера (JN4450 | JN4450-JN4460) + пагинация. */
  search: (
    filters: ArchiveFilters,
    numbers: string,
    page: number,
    pageSize: number,
    onlyGood = false
  ): Promise<ArchiveSearchResult> =>
    apiGet(
      `/api/archive/search?${queryOf(filters, numbers)}&onlyGood=${onlyGood}&page=${page}&pageSize=${pageSize}`
    ),

  /** Температурная таблица записи (точки psidatatemp). */
  tempTable: (recordId: number): Promise<TempTableRecord> =>
    apiGet(`/api/archive/temp-table?recordId=${recordId}`),

  /** Ссылка на CSV-экспорт текущей выборки (BOM + «;», скачивание браузером). */
  exportUrl: (filters: ArchiveFilters, numbers: string): string =>
    `/api/archive/export.csv?${queryOf(filters, numbers)}`,

  /** Журнал действий пользователя в архиве. */
  actionsLog: (limit = 100): Promise<{ count: number; entries: ArchiveActionEntry[] }> =>
    apiGet(`/api/archive/actions-log?limit=${limit}`),

  /** Журнал удалённых резонаторов (восстановимых). */
  deletedLog: (onlyActive = true): Promise<{ count: number; entries: DeletedLogEntry[] }> =>
    apiGet(`/api/archive/deleted-log?onlyActive=${onlyActive}`),

  /** Удаление выбранных записей со снимком JSON и записью в журнал. */
  delete: (ids: number[]): Promise<{ deleted: number; logId: number }> =>
    apiPost('/api/archive/delete', { ids }),

  /** Восстановление удалённой записи по id строки журнала удалений. */
  restore: (logId: number): Promise<{ restored: number; psidataId: number; n: string }> =>
    apiPost('/api/archive/restore', { logId }),
};
