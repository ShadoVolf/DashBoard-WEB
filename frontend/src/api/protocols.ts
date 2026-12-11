/** Клиент модуля «Протоколы ПСИ»: /api/protocols (issue #15/#16). */

import { apiGet, apiPost } from './client';

export interface ProtocolListItem {
  id: number;
  protokolN: number;
  psiType: string;
  msk: string;
  spc: string;
  date: string;
  measureId: number;
  countItems: number;
  totalItems: number;
  customer: string;
  pdfUrl: string;
}

export interface ProtocolNorm {
  min: number | null;
  max: number | null;
  use: boolean;
  code: string | null;
}

export interface ProtocolStats {
  by_param: Record<string, Record<string, number | null>>;
  total: Record<string, number>;
}

export interface ProtocolDetails {
  id: number;
  protokolN: number;
  psiType: string;
  msk: string;
  spc: string;
  tu: string;
  date: string;
  measureId: number;
  customer: string;
  dogovor: string;
  lotNumber: string;
  makeDate: string;
  count: number;
  columns: string[];
  roundMap: Record<string, number>;
  rows: (number | string)[][];
  headers: Record<string, string>;
  norms: Record<string, ProtocolNorm>;
  paramUnits: Record<string, string>;
  stats: ProtocolStats;
  pdfUrl: string;
}

export interface CreateProtocolBody {
  msk?: string | null;
  measureId?: number | null;
  numbers?: string | null;
  spc?: string | null;
  psiType: string;
  customer?: string;
  dogovor?: string;
  lotNumber?: string;
  notes?: string;
}

export interface CreateProtocolResult {
  id: number;
  protokolN: number;
  psiType: string;
  msk: string;
  spc: string;
  tu: string;
  count: number;
  totalCount: number;
  passCount: number;
  failCount: number;
  filename: string;
  pdfUrl: string;
  notes: string;
}

export const protocolsApi = {
  /** Формирование протокола: выборка → годные → БД (заголовок + снапшот) → PDF. */
  create: (body: CreateProtocolBody): Promise<CreateProtocolResult> =>
    apiPost('/api/protocols/create', body),

  /** Архив протоколов с реквизитами (фильтры МСК/спецификация/тип/номера). */
  list: (filters?: {
    msk?: string;
    spc?: string;
    psiType?: string;
    numbers?: string;
    limit?: number;
  }): Promise<{ count: number; protocols: ProtocolListItem[] }> => {
    const p = new URLSearchParams();
    if (filters?.msk) p.set('msk', filters.msk);
    if (filters?.spc) p.set('spc', filters.spc);
    if (filters?.psiType) p.set('psiType', filters.psiType);
    if (filters?.numbers) p.set('numbers', filters.numbers);
    if (filters?.limit) p.set('limit', String(filters.limit));
    return apiGet(`/api/protocols?${p.toString()}`);
  },

  /** Печатная форма протокола: заголовок + строки снапшота + нормы/статистика. */
  get: (id: number): Promise<ProtocolDetails> => apiGet(`/api/protocols/${id}`),

  /** Ссылка на повторную выгрузку PDF (QR = ID протокола). */
  pdfUrl: (id: number): string => `/api/protocols/${id}/pdf`,
};
