/** Клиент модуля «Статистика»: /api/stats, /api/measurements (issue #9/#10). */

import { apiGet, apiPost } from './client';

export interface SlotStatApi {
  max: number;
  min: number;
  mean: number;
  median: number;
  std: number;
  lowerBound: number | null;
  upperBound: number | null;
  anomalCount: number;
  badCount: number;
  total: number;
  yieldPct: number;
}

export interface KdeSeries {
  xs: number[];
  ys: number[];
  n: number;
}

export interface StatGroup {
  key: string;
  label: string;
  color: string;
  stats: SlotStatApi;
  kde: KdeSeries;
}

export interface StatSummary {
  param: string;
  unit: string;
  mode: 'slots' | 'msk';
  lowerBound: number | null;
  upperBound: number | null;
  clearAnomalies: boolean;
  count: number;
  groups: StatGroup[];
}

export interface MskBatch {
  msk: string;
  date: string;
  count: number;
  slots: number[];
}

export interface SummaryQuery {
  spc: string;
  msks: string[];
  slotIds: number[];
  param: string;
  lower: number | null;
  upper: number | null;
  clearAnomalies: boolean;
  withoutCap: boolean;
  mode: 'slots' | 'msk';
  mskDetailSlot: number | null;
  kdePoints?: number;
}

export const statsApi = {
  /** Партии МСК для фильтра (дата, количество, слоты). */
  batches: (spc: string): Promise<{ count: number; batches: MskBatch[] }> =>
    apiGet(`/api/measurements/batches?spc=${encodeURIComponent(spc)}`),

  /** Групповая сводка: статистика + кривые плотности по слотам/МСК (считает backend). */
  summary: (q: SummaryQuery): Promise<StatSummary> => apiPost('/api/stats/summary', q),

  /** Ссылка на CSV-сводку (скачивание браузером). */
  exportUrl: (q: SummaryQuery): string => {
    const p = new URLSearchParams();
    p.set('spc', q.spc);
    p.set('msks', q.msks.join(','));
    p.set('slots', q.slotIds.join(','));
    p.set('param', q.param);
    if (q.lower !== null) p.set('lower', String(q.lower));
    if (q.upper !== null) p.set('upper', String(q.upper));
    p.set('clear', String(q.clearAnomalies));
    p.set('withoutCap', String(q.withoutCap));
    p.set('mode', q.mode);
    if (q.mskDetailSlot !== null) p.set('mskDetailSlot', String(q.mskDetailSlot));
    return `/api/stats/export.csv?${p.toString()}`;
  },

  describe: (values: number[], lower: number | null, upper: number | null, clearAnomalies: boolean) =>
    apiPost<{ stats: SlotStatApi; cleanedValues: number[] }>('/api/stats/describe', {
      values,
      lower,
      upper,
      clearAnomalies,
    }),
};
