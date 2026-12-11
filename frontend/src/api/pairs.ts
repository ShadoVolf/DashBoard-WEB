/** Клиент модуля «Подбор пар»: /api/pairs (issue #17/#18). */

import { apiGet, apiPost } from './client';

export interface PairPoolItemApi {
  id: number;
  measureId: number;
  nNormalized: string;
  spc: string;
  msk: string;
  fValue: number; // ppm
  rValue: number; // Ом
  status: 'free' | 'used';
  pairId: number | null;
  addedAt: string;
}

export interface PairMatchStatsApi {
  poolTotal: number;
  poolFree: number;
  spec1Count: number;
  spec2Count: number;
  rejectedFNan: number;
  rejectedFPpm: number;
  rejectedRNan: number;
  rejectedROhm: number;
  candidates: number;
  selected: number;
  error: string | null;
}

export interface MatchedPairApi {
  poolId1: number;
  poolId2: number;
  measureId1: number;
  measureId2: number;
  n1: string;
  n2: string;
  spc1: string;
  spc2: string;
  msk1: string;
  msk2: string;
  f1: number | null;
  f2: number | null;
  r1: number | null;
  r2: number | null;
  signedDeltaF: number | null;
  deltaF: number | null;
  devFromTarget: number | null;
  deltaR: number | null;
}

export interface FormPairsBody {
  spec1: string;
  spec2: string;
  useF: boolean;
  useR: boolean;
  maxPpm: number;
  maxOhm: number;
  maxPairs: number;
  targetDeltaF: number;
  algorithm: 'min_diff' | 'max_count';
}

export interface SavedPair {
  id: number;
  measureId1: number;
  measureId2: number;
  n1: string;
  n2: string;
  spc1: string;
  spc2: string;
  msk1: string;
  msk2: string;
  f1: number;
  f2: number;
  r1: number | null;
  r2: number | null;
  signedDeltaF: number;
  deltaF: number;
  deltaR: number;
  createdAt: string;
  createdBy: string;
  notes: string;
}

export interface PairsLogEntry {
  id: number;
  operation: string;
  details: string;
  createdAt: string;
  createdBy: string;
}

export const pairsApi = {
  /** Пул резонаторов (resonator_pairs_pool). */
  pool: (onlyFree = false): Promise<{ count: number; pool: PairPoolItemApi[] }> =>
    apiGet(`/api/pairs/pool?onlyFree=${onlyFree}`),

  /** Добавление замера в пул по ID (идемпотентно) или по фильтрам spc/msk. */
  poolAdd: (body: { measureId?: number; spc?: string; msk?: string }): Promise<{
    measureId?: number;
    added?: number;
    measures?: number;
  }> => apiPost('/api/pairs/pool/add', body),

  /** Очистка пула (только свободные записи). */
  poolClear: (): Promise<{ deleted: number }> => apiPost('/api/pairs/pool/clear'),

  /** Удаление записей пула по id. */
  poolRemove: (ids: number[]): Promise<{ deleted: number }> =>
    apiPost('/api/pairs/pool/remove', { ids }),

  /** Возврат used → free (перед повторным подбором). */
  poolResetUsed: (): Promise<{ reset: number }> => apiPost('/api/pairs/pool/reset-used'),

  /** Матричный подбор пар (считает backend, алгоритм сверен с mathEngine.ts). */
  form: (body: FormPairsBody): Promise<{ pairs: MatchedPairApi[]; stats: PairMatchStatsApi }> =>
    apiPost('/api/pairs/form', body),

  /** Сохранение выбранных пар: resonator_pairs + пул → used. */
  save: (pairs: MatchedPairApi[], notes = ''): Promise<{ saved: number }> =>
    apiPost('/api/pairs/save', { pairs, notes }),

  /** Сохранённые пары из БД. */
  saved: (limit = 100): Promise<{ count: number; pairs: SavedPair[] }> =>
    apiGet(`/api/pairs/saved?limit=${limit}`),

  /** Журнал операций подбора пар. */
  log: (limit = 100): Promise<{ count: number; entries: PairsLogEntry[] }> =>
    apiGet(`/api/pairs/log?limit=${limit}`),
};
